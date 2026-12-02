"""Validated staff actions. Every write is scoped and audited in one transaction."""
from backend.utils.contact_validation import validate_name
import json
import math
from datetime import date
from backend.app.models.database import db
from backend.app.models.entities import BedStatus
from backend.app.services.access import authorize_actor
from backend.app.services.schedules import make_schedule, DAYS, local_now
from backend.app.services.inbox import expire_pending


def audit(conn,hospital_id,actor_id,action,details):
    conn.execute('INSERT INTO operations_audit(hospital_id,actor_user_id,action,details) VALUES (?,?,?,?)',
                 (hospital_id,actor_id,action,json.dumps(details)))


def save_doctor(actor_id,hospital_id,data,doctor_id=None):
    fields={}
    for key,minimum,maximum in [('name',2,120),('specialty',2,80),('qualification',2,160)]:
        value=str(data.get(key,'')).strip()
        if not minimum<=len(value)<=maximum or any(ord(c)<32 for c in value):
            raise ValueError(f'Enter a valid {key.replace("_"," ")} ({minimum}–{maximum} characters).')
        fields[key]=value
    fields['name'] = validate_name(fields['name'], "Doctor name")
    try:
        fields['experience_years']=int(data.get('experience_years',0))
        fields['consultation_fee']=float(data.get('consultation_fee',0))
    except (ValueError,TypeError):
        raise ValueError('Enter valid experience and consultation fee.') from None
    if not 0<=fields['experience_years']<=80 or not math.isfinite(fields['consultation_fee']) or not 0<=fields['consultation_fee']<=100000:
        raise ValueError('Experience must be 0–80 years and fee ₹0–100000.')
    is_active=int(str(data.get('is_active','1'))=='1')
    schedule=None
    if data.get('update_schedule')=='1' or doctor_id is None:
        days=data.getlist('days') if hasattr(data,'getlist') else data.get('days',[])
        schedule=make_schedule(days,data.get('start_time',''),data.get('end_time',''),data.get('slot_minutes',''))
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        authorize_actor(conn,actor_id,hospital_id,'doctors')
        expire_pending(conn)
        previous=conn.execute('SELECT * FROM doctors WHERE id=? AND hospital_id=?',(doctor_id,hospital_id)).fetchone() if doctor_id else None
        if doctor_id and not previous:
            raise ValueError('Doctor not found in this hospital.')
        if previous and ((schedule is not None and schedule!=previous['schedule_json']) or not is_active):
            if conn.execute("SELECT 1 FROM appointments WHERE doctor_id=? AND status IN ('pending','confirmed') AND appointment_date>=?",(doctor_id,local_now().date().isoformat())).fetchone():
                raise ValueError('Resolve future pending or confirmed appointments before changing the schedule or disabling this doctor.')
        schedule=schedule if schedule is not None else previous['schedule_json']
        fields['available_days']=', '.join(DAYS[d] for d in json.loads(schedule)['days']) if schedule else previous['available_days']
        fields.update(schedule_json=schedule,is_active=is_active)
        if previous:
            conn.execute('UPDATE doctors SET '+','.join(f'{key}=?' for key in fields)+' WHERE id=?',(*fields.values(),doctor_id))
        else:
            keys=','.join(fields)
            marks=','.join('?' for _ in fields)
            doctor_id=conn.execute(f'INSERT INTO doctors(hospital_id,{keys}) VALUES (?,{marks})',(hospital_id,*fields.values())).lastrowid
        audit(conn,hospital_id,actor_id,'doctor_saved',{'doctor_id':doctor_id,'active':bool(is_active),'schedule_changed':data.get('update_schedule')=='1'})
        return doctor_id


def set_leave(actor_id,hospital_id,doctor_id,day_text,remove=False):
    try:
        day=date.fromisoformat(day_text)
    except (ValueError,TypeError):
        raise ValueError('Choose a valid leave date.') from None
    if day<local_now().date():
        raise ValueError('Leave must be today or a future date.')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        authorize_actor(conn,actor_id,hospital_id,'doctors')
        expire_pending(conn)
        if not conn.execute('SELECT 1 FROM doctors WHERE id=? AND hospital_id=?',(doctor_id,hospital_id)).fetchone():
            raise ValueError('Doctor not found in this hospital.')
        if remove:
            conn.execute('DELETE FROM doctor_leave WHERE doctor_id=? AND day=?',(doctor_id,day_text))
        else:
            if conn.execute("SELECT 1 FROM appointments WHERE doctor_id=? AND appointment_date=? AND status IN ('pending','confirmed')",(doctor_id,day_text)).fetchone():
                raise ValueError('Resolve this day’s active appointments before adding leave.')
            conn.execute('INSERT OR IGNORE INTO doctor_leave(doctor_id,day) VALUES (?,?)',(doctor_id,day_text))
        audit(conn,hospital_id,actor_id,'leave_removed' if remove else 'leave_added',{'doctor_id':doctor_id,'day':day_text})


def set_staff(actor_id,hospital_id,target_id,role,active):
    if role not in ('hospital_admin','bed_operator','receptionist'):
        raise ValueError('Choose manager, bed operator or receptionist.')
    if actor_id==target_id:
        raise ValueError('Ask another manager or the superadmin to change your access.')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        actor=authorize_actor(conn,actor_id,hospital_id,'team')
        target=conn.execute('SELECT * FROM users WHERE id=?',(target_id,)).fetchone()
        if not target or target['hospital_id']!=hospital_id or target['role'] not in ('hospital_admin','bed_operator','receptionist'):
            raise ValueError('Choose an approved staff account from this hospital.')
        if actor['role']!='superadmin' and (target['role']=='hospital_admin' or role=='hospital_admin'):
            raise ValueError('Only the superadmin can grant or change manager access.')
        conn.execute('UPDATE users SET role=?,is_active=? WHERE id=?',(role,int(active),target_id))
        conn.execute('DELETE FROM sessions WHERE user_id=?',(target_id,))
        audit(conn,hospital_id,actor_id,'staff_access_changed',{'staff_id':target_id,'role':role,'active':bool(active)})


def bed_action(actor_id,hospital_id,kind,action,count,expected_revision):
    if kind not in ('icu','general') or action not in ('admit','discharge','clean_ready','maintenance','maintenance_ready'):
        raise ValueError('Choose a valid bed action.')
    if isinstance(count,bool) or not isinstance(count,int) or not 1<=count<=100000:
        raise ValueError('Bed count must be a whole number between 1 and 100000.')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        authorize_actor(conn,actor_id,hospital_id,'beds')
        before=conn.execute('SELECT * FROM bed_status WHERE hospital_id=?',(hospital_id,)).fetchone()
        if not before or not BedStatus(**dict(before)).is_usable:
            raise ValueError('Publish a fresh complete census before recording bed actions.')
        revision=conn.execute('SELECT COALESCE(MAX(id),0) FROM bed_update_audit WHERE hospital_id=?',(hospital_id,)).fetchone()[0]
        if revision!=expected_revision:
            raise ValueError('Another bed update was saved. Refresh this page before trying again.')
        counts={state:before[f'{state}_{kind}_beds'] for state in ('available','cleaning','maintenance')}
        counts['occupied']=before[f'total_{kind}_beds']-sum(counts.values())
        source,destination={'admit':('available','occupied'),'discharge':('occupied','cleaning'),
            'clean_ready':('cleaning','available'),'maintenance':('available','maintenance'),
            'maintenance_ready':('maintenance','available')}[action]
        if counts[source]<count:
            raise ValueError(f'Only {counts[source]} {kind.upper()} beds are in the required starting state.')
        counts[source]-=count;counts[destination]+=count
        conn.execute(f'UPDATE bed_status SET available_{kind}_beds=?,cleaning_{kind}_beds=?,maintenance_{kind}_beds=? WHERE hospital_id=?',
                     (counts['available'],counts['cleaning'],counts['maintenance'],hospital_id))
        # A delta does not renew the full census timestamp. Staff must periodically
        # reconfirm both wards and equipment; one action cannot keep stale data fresh.
        after=conn.execute('SELECT * FROM bed_status WHERE hospital_id=?',(hospital_id,)).fetchone()
        conn.execute('INSERT INTO bed_update_audit(hospital_id,actor_user_id,before_census,after_census) VALUES (?,?,?,?)',
                     (hospital_id,actor_id,json.dumps(dict(before)),json.dumps(dict(after))))
        audit(conn,hospital_id,actor_id,'bed_'+action,{'ward':kind,'count':count})
