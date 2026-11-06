"""Operations endpoints kept separate from public hospital discovery."""
import json
from fastapi import APIRouter, Request, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import RedirectResponse, Response
from backend.app.models.database import db
from backend.app.services.access import (require_user,require_staff,require_superadmin,require_permission,
    check_hospital_access,can)
from backend.app.services.schedules import available_slots, DAYS, local_now, available_weekdays, slot_bounds
from backend.app.services.hospital_operations import save_doctor,set_leave,set_staff,bed_action
from backend.app.services.inbox import messages
from backend.app.services.backup_service import full_backup,restore_backup,MAX_BACKUP_BYTES
from backend.app.services.auth_service import auth_service

operations_router=APIRouter()


def render(request,name,**context):
    # Imported only after app/template setup to avoid circular initialization.
    from backend.main import render as page
    return page(request,name,**context)


def dashboard_context(user,hospital_id=None,tab='overview'):
    hospitals=db.get_all_hospitals()
    if user['role']!='superadmin':
        hospitals=[h for h in hospitals if h.id==user['hospital_id']]
    hospital_id=hospital_id or (hospitals[0].id if hospitals else None)
    hospital=next((h for h in hospitals if h.id==hospital_id),None)
    if hospital_id and not hospital:
        raise HTTPException(403,'You cannot manage this hospital.')
    allowed=['overview']+[name for name in ('beds','appointments','doctors','team') if can(user,name)]
    if tab not in allowed:
        raise HTTPException(403,'Your role cannot open this section.')
    context=dict(hospitals=hospitals,hospital=hospital,tab=tab,tabs=allowed,days=DAYS,
                 today=local_now().date().isoformat(),can=lambda permission:can(user,permission),
                 appointments=[],doctors=[],team=[],audit=[],revision=0,message=None,error=None,active_page='admin')
    if hospital:
        if can(user,'appointments'):
            context['appointments']=db.get_appointments_for_hospital(hospital.id)
        with db.get_connection() as conn:
            if can(user,'doctors'):
                doctors=[dict(r) for r in conn.execute('SELECT * FROM doctors WHERE hospital_id=? ORDER BY is_active DESC,name',(hospital.id,))]
                for doctor in doctors:
                    if doctor['schedule_json']:
                        roster=json.loads(doctor['schedule_json']); first,last=slot_bounds(roster['slots'][0]),slot_bounds(roster['slots'][-1])
                        doctor['editor']=dict(days=roster['days'],start=first[0].strftime('%H:%M'),end=last[1].strftime('%H:%M'),minutes=(first[1].hour*60+first[1].minute)-(first[0].hour*60+first[0].minute))
                    else:
                        doctor['editor']=dict(days=sorted(available_weekdays(doctor['available_days'])),start='09:00',end='17:00',minutes=30)
                    doctor['leave']=[r[0] for r in conn.execute('SELECT day FROM doctor_leave WHERE doctor_id=? AND day>=? ORDER BY day',(doctor['id'],context['today']))]
                context['doctors']=doctors
            if can(user,'team'):
                context['team']=[dict(r) for r in conn.execute("SELECT id,username,full_name,role,is_active FROM users WHERE hospital_id=? AND role IN ('hospital_admin','bed_operator','receptionist') ORDER BY full_name",(hospital.id,))]
            if can(user,'beds'):
                context['revision']=conn.execute('SELECT COALESCE(MAX(id),0) FROM bed_update_audit WHERE hospital_id=?',(hospital.id,)).fetchone()[0]
                context['audit']=[dict(r) for r in conn.execute('''SELECT a.action,a.details,a.created_at,u.full_name FROM operations_audit a
                    LEFT JOIN users u ON u.id=a.actor_user_id WHERE a.hospital_id=? AND a.action LIKE 'bed_%' ORDER BY a.id DESC LIMIT 12''',(hospital.id,))]
                for item in context['audit']:
                    item['details']=json.loads(item['details'])
    return context


@operations_router.get('/admin/workspace')
def workspace(request:Request,hospital_id:int|None=None,tab:str='overview',msg:str|None=Query(None,max_length=250)):
    user=require_staff(request)
    context=dashboard_context(user,hospital_id,tab);context['message']=msg
    return render(request,'operations.html',**context)


@operations_router.post('/admin/workspace/{section}')
async def operate(request:Request,section:str):
    if section not in ('doctors','leave','team','beds'):
        raise HTTPException(404,'Action not found.')
    user=require_permission(request,{'leave':'doctors'}.get(section,section))
    data=await request.form()
    try:
        hospital_id=int(data.get('hospital_id',''))
    except ValueError:
        raise HTTPException(422,'Choose a hospital.') from None
    check_hospital_access(user,hospital_id)
    tab='doctors' if section=='leave' else section
    try:
        if section=='doctors':
            save_doctor(user['user_id'],hospital_id,data,int(data['doctor_id']) if data.get('doctor_id') else None)
        elif section=='leave':
            set_leave(user['user_id'],hospital_id,int(data.get('doctor_id','')),data.get('day',''),data.get('remove')=='1')
        elif section=='team':
            set_staff(user['user_id'],hospital_id,int(data.get('staff_id','')),data.get('role'),data.get('active')=='1')
        else:
            bed_action(user['user_id'],hospital_id,data.get('kind'),data.get('action'),int(data.get('count','')),int(data.get('revision','')))
    except ValueError as exc:
        context=dashboard_context(user,hospital_id,tab);context['error']=str(exc);context['submitted']=dict(data)
        return render(request,'operations.html',status_code=400,**context)
    return RedirectResponse(f'/admin/workspace?hospital_id={hospital_id}&tab={tab}&msg=Changes+saved.',status_code=303)


@operations_router.get('/api/v1/doctors/{doctor_id}/slots')
def slots(doctor_id:int,date:str=Query(...,min_length=10,max_length=10)):
    try:
        return available_slots(doctor_id,date)
    except LookupError as exc:
        raise HTTPException(404,str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@operations_router.get('/notifications')
def inbox_page(request:Request):
    user=require_user(request)
    return render(request,'notifications.html',notifications=messages(user),active_page='notifications')


@operations_router.get('/api/v1/notifications')
def inbox_api(request:Request):
    notifications=messages(require_user(request))
    return {'unread':sum(n['read_at'] is None for n in notifications),
            'notifications':[{k:n[k] for k in ('id','appointment_id','event','created_at','read_at')} for n in notifications]}


@operations_router.post('/notifications/read')
def mark_read(request:Request):
    user=require_user(request)
    with db.get_connection() as conn:
        conn.execute('UPDATE notifications SET read_at=CURRENT_TIMESTAMP WHERE user_id=? AND read_at IS NULL',(user['user_id'],))
    return RedirectResponse('/notifications',status_code=303)


@operations_router.get('/settings/backup-database')
def backup_download(request:Request):
    require_superadmin(request)
    return Response(full_backup(),media_type='application/vnd.sqlite3',
                    headers={'Content-Disposition':'attachment; filename=HealthScout-full-backup.db'})


@operations_router.post('/settings/restore-database')
async def restore(request:Request,backup:UploadFile=File(...),password:str=Form(...),confirmation:str=Form(...)):
    user=require_superadmin(request)
    try:
        if confirmation!='RESTORE' or not auth_service.authenticate_user(user['username'],password):
            raise ValueError('Enter your current password and type RESTORE to confirm replacing the database.')
        payload=await backup.read(MAX_BACKUP_BYTES+1)
        restore_backup(payload,user['user_id'])
    except ValueError as exc:
        return render(request,'settings.html',error=str(exc),status_code=400)
    finally:
        await backup.close()
    response=RedirectResponse('/login?error=Database+restored.+Sign+in+with+an+account+from+the+backup.',status_code=303)
    from backend.config import config
    response.delete_cookie(config.SESSION_COOKIE_NAME)
    return response
