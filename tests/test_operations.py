"""Integration regressions for hospital workflow, privacy, races and restoration."""
import io
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta,datetime,timezone
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.app.models.database import db
from tests.dates import future_monday
from backend.app.models.entities import UserRole
from backend.app.services.hospital_operations import save_doctor,set_leave,set_staff,bed_action
from backend.app.services.schedules import available_slots,make_schedule
from backend.app.services.booking_service import create_booking
from backend.app.services.backup_service import full_backup,restore_backup
from backend.app.services.inbox import messages


def day():
    return future_monday()


def user(username,role,hospital=1):
    return db.create_user(username,username+'@example.invalid','Secure-demo-pass-123','Synthetic '+username,role,hospital)


def signed_in(account):
    client=TestClient(app)
    assert client.post('/login',data={'username':account.username,'password':'Secure-demo-pass-123'},follow_redirects=False).status_code==303
    return client


def doctor_data(**changes):
    return dict(name='Dr. Synthetic',specialty='General Medicine',qualification='MBBS',
        consultation_fee='450',experience_years='6',days=[str(i) for i in range(7)],
        start_time='09:00',end_time='11:00',slot_minutes='30',update_schedule='1',is_active='1',**changes)


def booking(doctor_id=1,hospital_id=1,slot='10:00 AM - 11:00 AM'):
    return create_booking(user_id=db.get_user_by_username('patient1').id,hospital_id=hospital_id,doctor_id=doctor_id,
        patient_name='Synthetic Patient',patient_phone='9000000000',patient_email=None,
        appointment_date=day(),time_slot=slot,reason='SYNTHETIC PRIVATE REASON')


def context(account):
    return dict(user_id=account.id,role=account.role.value,hospital_id=account.hospital_id)


def revision():
    with db.get_connection() as conn:
        return conn.execute('SELECT COALESCE(MAX(id),0) FROM bed_update_audit WHERE hospital_id=1').fetchone()[0]


def test_role_matrix_and_patient_privacy():
    appointment=booking()
    operator=user('bed.operator',UserRole.BED_OPERATOR)
    receptionist=user('reception',UserRole.RECEPTIONIST)
    manager=user('manager',UserRole.HOSPITAL_ADMIN)
    for account,bed_allowed,appt_allowed,manage_allowed in [(operator,True,False,False),(receptionist,False,True,False),(manager,True,True,True)]:
        with signed_in(account) as client:
            assert client.get('/admin').status_code==200
            assert client.get('/admin/workspace?tab=beds').status_code==(200 if bed_allowed else 403)
            assert client.get('/api/v1/export/appointments/csv').status_code==(200 if appt_allowed else 403)
            assert client.get(f'/appointments/{appointment.id}/slip').status_code==(200 if appt_allowed else 404)
            assert client.get('/admin/workspace?tab=doctors').status_code==(200 if manage_allowed else 403)
            assert client.get('/admin/workspace?tab=team').status_code==(200 if manage_allowed else 403)
            assert client.get('/admin/workspace?hospital_id=2').status_code==403
            assert client.get('/settings/backup-database').status_code==403
            body=client.get('/admin').text
            assert 'SYNTHETIC PRIVATE REASON' not in body
            assert client.post('/api/v1/hospitals/1/beds',json={'available_icu_beds':1,'available_general_beds':1}).status_code==(200 if bed_allowed else 403)


def test_staff_deactivation_revokes_sessions_and_cannot_escalate():
    manager=user('manager',UserRole.HOSPITAL_ADMIN)
    receptionist=user('reception',UserRole.RECEPTIONIST)
    with signed_in(receptionist) as client:
        assert client.get('/admin').status_code==200
        with pytest.raises(ValueError):set_staff(manager.id,1,receptionist.id,'hospital_admin',True)
        with pytest.raises(ValueError):set_staff(manager.id,1,manager.id,'receptionist',False)
        set_staff(manager.id,1,receptionist.id,'receptionist',False)
        assert client.get('/admin',follow_redirects=False).status_code==303
        assert client.post('/login',data={'username':receptionist.username,'password':'Secure-demo-pass-123'}).status_code==401
        assert not db.get_user_by_id(receptionist.id).is_active


def test_doctor_creation_schedule_booking_and_leave(admin_client):
    admin=db.get_user_by_username('admin')
    identifier=save_doctor(admin.id,1,doctor_data())
    expected=['09:00 AM - 09:30 AM','09:30 AM - 10:00 AM','10:00 AM - 10:30 AM','10:30 AM - 11:00 AM']
    assert available_slots(identifier,day())['slots']==expected
    appointment=booking(identifier,slot=expected[0])
    assert appointment.consultation_fee==450
    assert expected[0] not in available_slots(identifier,day())['slots']
    with pytest.raises(ValueError):set_leave(admin.id,1,identifier,day())
    changed=doctor_data();changed['start_time']='10:00'
    with pytest.raises(ValueError):save_doctor(admin.id,1,changed,identifier)
    db.update_appointment_status(appointment.id,'cancelled',actor_user_id=admin.id)
    set_leave(admin.id,1,identifier,day())
    assert available_slots(identifier,day())['slots']==[]
    with pytest.raises(ValueError,match='leave'):booking(identifier,slot=expected[0])
    set_leave(admin.id,1,identifier,day(),True)
    assert available_slots(identifier,day())['slots']==expected
    changed=doctor_data();changed['is_active']='0'
    save_doctor(admin.id,1,changed,identifier)
    assert identifier not in [d.id for d in db.get_hospital_by_id(1).doctors]
    assert db.get_appointment_by_id(appointment.id) is not None
    with pytest.raises(LookupError):available_slots(identifier,day())


@pytest.mark.parametrize('changes',[{'days':[]},{'days':['7']},{'start_time':'18:00','end_time':'09:00'},
    {'consultation_fee':'nan'},{'consultation_fee':'-1'},{'experience_years':'100'},
    {'slot_minutes':'0'},{'name':'<\n>'}])
def test_invalid_doctor_never_saved(changes):
    data=doctor_data();data.update(changes)
    with pytest.raises(ValueError):save_doctor(db.get_user_by_username('admin').id,1,data)


def test_doctor_actions_scope_and_live_permissions():
    operator=user('operator',UserRole.BED_OPERATOR)
    manager=user('manager',UserRole.HOSPITAL_ADMIN)
    with pytest.raises(ValueError):save_doctor(operator.id,1,doctor_data())
    with pytest.raises(ValueError):save_doctor(manager.id,2,doctor_data())
    with pytest.raises(ValueError):set_leave(manager.id,2,4,day())


def test_custom_slot_concurrency_has_one_winner():
    identifier=save_doctor(db.get_user_by_username('admin').id,1,doctor_data())
    def reserve(_):
        try:return booking(identifier,slot='09:00 AM - 09:30 AM').id
        except ValueError:return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(result is not None for result in pool.map(reserve,range(4)))==1


def test_expiry_frees_slot_notifies_once_and_never_revives():
    receptionist=user('reception',UserRole.RECEPTIONIST)
    appointment=booking()
    with db.get_connection() as conn:conn.execute('UPDATE appointments SET expires_at=? WHERE id=?',(int(time.time())-1,appointment.id))
    assert db.expire_pending_appointments()==1
    assert db.expire_pending_appointments()==0
    assert db.get_appointment_by_id(appointment.id).status.value=='expired'
    with pytest.raises(ValueError):db.update_appointment_status(appointment.id,'confirmed')
    replacement=booking();assert replacement.id!=appointment.id
    for account in [db.get_user_by_username('patient1'),receptionist]:
        inbox=messages(context(account))
        assert len([n for n in inbox if n['appointment_id']==appointment.id and n['event']=='expired'])==1


def test_inbox_is_private_and_demotion_removes_hospital_messages(citizen_client):
    receptionist=user('reception',UserRole.RECEPTIONIST)
    stranger=user('stranger',UserRole.CITIZEN,None)
    appointment=booking()
    with signed_in(stranger) as client:assert client.get('/api/v1/notifications').json()['notifications']==[]
    with signed_in(receptionist) as client:
        assert client.get('/api/v1/notifications').json()['unread']==1
        admin=db.get_user_by_username('admin')
        set_staff(admin.id,1,receptionist.id,'bed_operator',True)
        assert messages({'user_id':receptionist.id,'role':'bed_operator','hospital_id':1})==[]
    assert citizen_client.get('/api/v1/notifications').json()['unread']==1
    citizen_client.post('/notifications/read')
    assert citizen_client.get('/api/v1/notifications').json()['unread']==0


def test_bed_actions_preserve_capacity_and_audit_and_detect_stale_writes():
    operator=user('operator',UserRole.BED_OPERATOR)
    db.update_bed_counts(1,5,10,total_icu=10,total_general=20,actor_user_id=operator.id)
    timestamp=db.get_hospital_by_id(1).bed_status.last_updated
    original_revision=revision()
    for action in ['admit','discharge','clean_ready','maintenance','maintenance_ready']:
        bed_action(operator.id,1,'icu',action,1,revision())
        bed=db.get_hospital_by_id(1).bed_status
        assert bed.last_updated==timestamp
        assert sum([bed.available_icu_beds,bed.cleaning_icu_beds,bed.maintenance_icu_beds])<=10
    assert db.get_hospital_by_id(1).bed_status.available_icu_beds==5
    with pytest.raises(ValueError,match='Another bed update'):bed_action(operator.id,1,'icu','admit',1,original_revision)
    with pytest.raises(ValueError):bed_action(operator.id,1,'icu','admit',6,revision())
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM operations_audit WHERE action LIKE 'bed_%'").fetchone()[0]==5
        conn.execute("UPDATE bed_status SET last_updated='2000-01-01' WHERE hospital_id=1")
    with pytest.raises(ValueError,match='fresh'):bed_action(operator.id,1,'icu','admit',1,revision())


def test_full_census_rejects_impossible_categories(admin_client):
    response=admin_client.post('/api/v1/hospitals/1/beds',json={'total_icu_beds':10,'available_icu_beds':5,'cleaning_icu_beds':6,'available_general_beds':10})
    assert response.status_code==422
    response=admin_client.post('/admin/update-beds',data={'hospital_id':1,'available_icu':5,'total_icu':10,'available_general':10,'cleaning_icu_beds':2,'maintenance_icu_beds':1})
    assert response.status_code==200
    bed=db.get_hospital_by_id(1).bed_status
    assert (bed.cleaning_icu_beds,bed.maintenance_icu_beds)==(2,1)


def test_backup_round_trip_and_session_revocation(admin_client,tmp_path):
    appointment=booking()
    snapshot=full_backup()
    target=tmp_path/'snapshot.db';target.write_bytes(snapshot)
    with sqlite3.connect(target) as conn:
        assert conn.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]==0
        assert conn.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]==1
    db.update_appointment_status(appointment.id,'confirmed')
    safety=restore_backup(snapshot,db.get_user_by_username('admin').id)
    assert (db.db_path.parent/'backups'/safety).is_file()
    assert db.get_appointment_by_id(appointment.id).status.value=='pending'
    with db.get_connection() as conn:assert conn.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]==0
    assert admin_client.get('/settings',follow_redirects=False).status_code==303


def test_backup_schema_tampering_is_rejected_without_data_changes(tmp_path):
    booking();target=tmp_path/'tampered.db';target.write_bytes(full_backup())
    with sqlite3.connect(target) as conn:
        conn.execute('CREATE TABLE surprise(payload TEXT)')
    conn.close()
    with pytest.raises(ValueError,match='schema'):restore_backup(target.read_bytes(),db.get_user_by_username('admin').id)
    assert len(db.get_all_appointments())==1


@pytest.mark.parametrize('payload',[b'not sqlite',b'SQLite format 3\x00'+b'x'*1000])
def test_damaged_backup_rejected(payload):
    with pytest.raises(ValueError):restore_backup(payload,db.get_user_by_username('admin').id)


def test_restore_requires_password_and_explicit_confirmation(admin_client,citizen_client):
    data={'password':'incorrect','confirmation':'RESTORE'}
    files={'backup':('backup.db',full_backup(),'application/vnd.sqlite3')}
    assert citizen_client.post('/settings/restore-database',data=data,files=files).status_code==403
    assert admin_client.post('/settings/restore-database',data=data,files=files).status_code==400
    data={'password':'admin123','confirmation':'WRONG'}
    assert admin_client.post('/settings/restore-database',data=data,files=files).status_code==400


def test_operations_pages_and_dynamic_slot_api(admin_client,client):
    for tab in ['overview','beds','appointments','doctors','team']:
        assert admin_client.get('/admin/workspace?tab='+tab).status_code==200
    assert admin_client.get('/settings').status_code==200
    assert client.get('/api/v1/doctors/1/slots?date='+day()).status_code==200
    assert client.get('/api/v1/doctors/1/slots?date=not-a-date').status_code==422
    response=client.get('/api/v1/doctors/1/slots?date='+day())
    assert 'patient' not in response.text
    assert response.headers['cache-control']=='no-store'
    assert client.post('/admin/workspace/beds',headers={'Origin':'https://untrusted.invalid'},data={}).status_code==403


def test_stale_full_census_cannot_overwrite_newer_actions():
    operator=user('operator',UserRole.BED_OPERATOR)
    db.update_bed_counts(1,5,10,actor_user_id=operator.id)
    initial=revision()
    bed_action(operator.id,1,'icu','admit',1,initial)
    with pytest.raises(ValueError,match='Another bed update'):
        db.update_bed_counts(1,5,10,actor_user_id=operator.id,expected_revision=initial)
    assert db.get_hospital_by_id(1).bed_status.available_icu_beds==4


def test_cleaning_and_maintenance_are_not_counted_as_occupied():
    from backend.app.services.analyzer import analytics_engine
    db.update_bed_counts(1,5,10,total_icu=10,total_general=20,cleaning_icu_beds=2,maintenance_icu_beds=1)
    bed=db.get_hospital_by_id(1).bed_status
    assert bed.icu_occupancy_rate==20
    row=analytics_engine.load_hospitals_dataframe().set_index('id').loc[1]
    assert row['occupied_icu_beds']==2


def test_census_chart_includes_cleaning_and_maintenance(monkeypatch):
    from matplotlib.axes import Axes
    from backend.app.services.visualizer import visualizer_engine
    from backend.app.services.analyzer import analytics_engine
    db.update_bed_counts(1,5,10,total_icu=10,total_general=20,cleaning_icu_beds=2,maintenance_icu_beds=1)
    captured=[];original=Axes.pie
    def capture(self,sizes,*args,**kwargs):
        captured.extend(sizes)
        return original(self,sizes,*args,**kwargs)
    monkeypatch.setattr(Axes,'pie',capture)
    assert visualizer_engine.generate_bed_census_pie().startswith('data:image/png;base64,')
    summary=analytics_engine.get_summary_kpis()
    assert sum(captured)==summary['total_icu_beds']+summary['total_general_beds']
    assert captured[-1]==3
