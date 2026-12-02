"""Verification boundaries and email delivery; all data lives in disposable test databases."""
import re
import time
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import pytest
from backend.app.models.database import db
from backend.app.services import staff_verification as v
from backend.app.services.hospital_registration import submit_application, review_application

EVIDENCE=dict(source_url='https://facility.abdm.gov.in/test-record',authority_reference='Test fixture: signed management authorization reviewed.',evidence_confirmed=True)
CSV=b'employee_id,full_name,email,role\nEMP01,Test Staff,employee@example.test,receptionist\n'


def setup_roster():
    admin=db.get_user_by_username('admin').id
    citizen=db.get_user_by_username('patient1').id
    with db.get_connection() as conn:
        v.record_verification(conn,admin,2,'TEST-LICENCE',EVIDENCE['source_url'],EVIDENCE['authority_reference'],True)
    v.import_roster(admin,2,CSV)
    return admin,citizen


@pytest.fixture
def mail(monkeypatch):
    delivered=[]
    monkeypatch.setattr(v,'mail_ready',lambda:True)
    monkeypatch.setattr(v,'send_otp',lambda address,code:delivered.append((address,code)))
    return delivered


def test_roster_email_activation_and_revocation(citizen_client,admin_client,mail):
    admin,uid=setup_roster()
    response=citizen_client.post('/staff-verification/request',data={'hospital_id':2,'employee_id':'emp01','email':'EMPLOYEE@example.test'})
    assert response.status_code==200
    assert mail[0][0]=='employee@example.test'
    code=mail[0][1]
    assert code not in response.text
    with db.get_connection() as conn:
        row=conn.execute('SELECT * FROM staff_otps WHERE user_id=?',(uid,)).fetchone()
        assert code not in row['digest'] and len(row['digest'])==64
    assert citizen_client.get('/admin').status_code==403
    response=citizen_client.post('/staff-verification/confirm',data={'code':code},follow_redirects=False)
    assert response.status_code==303 and response.headers['location'].startswith('/admin/login')
    user=db.get_user_by_id(uid)
    assert user.role.value=='receptionist' and user.hospital_id==2
    assert citizen_client.get('/admin',follow_redirects=False).status_code in (303,401)
    citizen_client.post('/admin/login',data={'username':'patient1','password':'citizen123'})
    assert citizen_client.get('/admin').status_code==200
    with db.get_connection() as conn:
        roster=conn.execute('SELECT id FROM staff_roster').fetchone()[0]
    assert admin_client.post(f'/admin/verification/roster/{roster}/revoke',data={'hospital_id':2}).status_code==200
    assert db.get_user_by_id(uid).role.value=='citizen'
    assert citizen_client.get('/admin',follow_redirects=False).status_code in (303,401)
    with pytest.raises(ValueError): v.confirm_otp(uid,code)


def test_no_verification_no_upload_and_no_self_approval(citizen_client,admin_client):
    admin=db.get_user_by_username('admin').id
    with pytest.raises(ValueError,match='official-source'):v.import_roster(admin,2,CSV)
    assert citizen_client.post('/admin/verification',data={'hospital_id':2,'registration_number':'ABC',**EVIDENCE}).status_code==403
    assert citizen_client.get('/admin/verification').status_code==403
    for source in ['https://example.com','https://gov.in.evil.test','javascript:alert(1)','http://facility.abdm.gov.in/','https://user@facility.abdm.gov.in/']:
        with pytest.raises(ValueError):v.evidence('ABC',source,'Signed letter checked.',True)
    with pytest.raises(ValueError):v.evidence('ABC',EVIDENCE['source_url'],'Signed letter checked.',False)


def test_atomic_upload_and_scope(admin_client):
    admin,_=setup_roster()
    duplicate=CSV+b'EMP02,Another Staff,employee@example.test,bed_operator\n'
    with pytest.raises(ValueError):v.import_roster(admin,2,duplicate)
    with pytest.raises(ValueError):v.import_roster(admin,2,CSV.replace(b'receptionist',b'superadmin'))
    manager=db.create_user('manager','manager@example.test','Manager-password-123','Test Manager')
    with db.get_connection() as conn:conn.execute("UPDATE users SET role='hospital_admin',hospital_id=1 WHERE id=?",(manager.id,))
    with pytest.raises(ValueError):v.import_roster(manager.id,2,CSV)
    with db.get_connection() as conn:assert conn.execute('SELECT COUNT(*) FROM staff_roster').fetchone()[0]==1
    assert admin_client.post('/admin/verification/roster',data={'hospital_id':2},files={'file':('staff.csv',b'x'*100001,'text/csv')}).status_code==400


def test_wrong_expired_replayed_and_rate_limits(mail):
    _,uid=setup_roster()
    v.request_otp(uid,2,'EMP01','employee@example.test');code=mail[-1][1]
    with pytest.raises(ValueError,match='60 seconds'):v.request_otp(uid,2,'EMP01','employee@example.test')
    wrong='000000' if code!='000000' else '000001'
    for _ in range(5):
        with pytest.raises(ValueError,match='Incorrect'):v.confirm_otp(uid,wrong)
    with pytest.raises(ValueError,match='expired'):v.confirm_otp(uid,code)
    with db.get_connection() as conn:
        assert conn.execute('SELECT attempts FROM staff_otps').fetchone()[0]==5
        conn.execute('UPDATE staff_otp_requests SET sent_at=sent_at-61')
    v.request_otp(uid,2,'EMP01','employee@example.test')
    with db.get_connection() as conn:conn.execute('UPDATE staff_otps SET expires_at=0')
    with pytest.raises(ValueError,match='expired'):v.confirm_otp(uid,mail[-1][1])
    assert db.get_user_by_id(uid).role.value=='citizen'


def test_stale_roster_wrong_email_and_delivery_failure(mail,monkeypatch):
    admin,uid=setup_roster()
    with pytest.raises(ValueError,match='No eligible'):v.request_otp(uid,2,'EMP01','other@example.test')
    v.request_otp(uid,2,'EMP01','employee@example.test');code=mail[-1][1]
    with db.get_connection() as conn:rid=conn.execute('SELECT id FROM staff_roster').fetchone()[0]
    v.revoke_roster(admin,2,rid)
    with pytest.raises(ValueError):v.confirm_otp(uid,code)
    # New active row, same applicant; SMTP failure leaves no usable OTP.
    v.import_roster(admin,2,CSV.replace(b'EMP01',b'EMP02').replace(b'employee@',b'other@'))
    with db.get_connection() as conn:conn.execute('DELETE FROM staff_otp_requests')
    def failed(*args):raise ValueError('Email delivery failed')
    monkeypatch.setattr(v,'send_otp',failed)
    with pytest.raises(ValueError,match='delivery'):v.request_otp(uid,2,'EMP02','other@example.test')
    with db.get_connection() as conn:assert conn.execute('SELECT COUNT(*) FROM staff_otps').fetchone()[0]==0


def test_concurrent_claim_only_once(mail):
    _,uid=setup_roster();v.request_otp(uid,2,'EMP01','employee@example.test')
    def claim(_):
        try:v.confirm_otp(uid,mail[0][1]);return True
        except ValueError:return False
    with ThreadPoolExecutor(max_workers=2) as pool:assert sorted(pool.map(claim,range(2)))==[False,True]


def test_legacy_staff_approval_cannot_bypass_otp():
    _,uid=setup_roster()
    with pytest.raises(ValueError,match='email verification'):
        submit_application(uid,dict(kind='staff',hospital_id='2',contact_role='Staff',contact_phone='9876543210'))
    with db.get_connection() as conn:
        rid=conn.execute("INSERT INTO hospital_applications(user_id,kind,details,hospital_id) VALUES(?,'staff','{}',2)",(uid,)).lastrowid
    with pytest.raises(ValueError,match='email OTP'):
        review_application(rid,db.get_user_by_username('admin').id,'approved','Test legacy request.',True)


def test_no_mail_configuration_fails_closed(monkeypatch, citizen_client):
    setup_roster();monkeypatch.setattr(v,'mail_ready',lambda:False)
    r=citizen_client.post('/staff-verification/request',data={'hospital_id':2,'employee_id':'EMP01','email':'employee@example.test'})
    assert r.status_code==400 and 'not configured' in r.text
    with db.get_connection() as conn:assert not conn.execute('SELECT 1 FROM staff_otps').fetchone()


def test_smtp_transport_uses_tls_and_only_recipient(monkeypatch):
    events=[]
    class SMTP:
        def __init__(self,*args,**kwargs):events.append(('connect',args))
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def starttls(self,**kwargs):events.append(('tls',))
        def login(self,*args):events.append(('login',))
        def send_message(self,msg):events.append(('message',msg))
    monkeypatch.setattr(v,'config',SimpleNamespace(SMTP_HOST='smtp.example.test',SMTP_PORT=587,SMTP_FROM='sender@example.test',SMTP_USERNAME='sender',SMTP_PASSWORD='fake-test-secret',SMTP_SSL=False))
    monkeypatch.setattr(v.smtplib,'SMTP',SMTP)
    v.send_otp('employee@example.test','123456')
    assert [e[0] for e in events]==['connect','tls','login','message']
    msg=events[-1][1]
    assert msg['To']=='employee@example.test' and '123456' in msg.get_content()
    assert 'fake-test-secret' not in msg.get_content()


def test_other_user_cannot_use_code_and_only_roster_role_is_granted(mail):
    _,uid=setup_roster()
    other=db.create_user('otherstaff','otherstaff@example.test','Other-staff-password','Other Staff')
    v.request_otp(uid,2,'EMP01','employee@example.test')
    with pytest.raises(ValueError):v.confirm_otp(other.id,mail[0][1])
    assert db.get_user_by_id(other.id).role.value=='citizen'
    v.confirm_otp(uid,mail[0][1])
    assert db.get_user_by_id(uid).role.value=='receptionist'


def test_roster_routes_block_cross_origin_and_private_data(client,citizen_client,admin_client):
    setup_roster()
    assert 'employee@example.test' not in client.get('/routine').text
    assert citizen_client.get('/admin/verification?hospital_id=2').status_code==403
    response=admin_client.post('/admin/verification/roster',data={'hospital_id':2},files={'file':('staff.csv',CSV,'text/csv')},headers={'origin':'https://evil.example'})
    assert response.status_code==403


def test_new_hospital_without_evidence_rolls_back():
    from tests.test_hospital_onboarding import application,ids
    uid,admin=ids();application_id=submit_application(uid,application())
    with pytest.raises(ValueError,match='official registry'):
        review_application(application_id,admin,'approved','Management verified.',True)
    with db.get_connection() as conn:
        assert not conn.execute("SELECT 1 FROM hospitals WHERE code='RURAL-TEST'").fetchone()
        assert conn.execute('SELECT status FROM hospital_applications WHERE id=?',(application_id,)).fetchone()[0]=='pending'
    assert db.get_user_by_id(uid).role.value=='citizen'
