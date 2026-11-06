"""Onboarding, authorization and public census regressions on disposable databases."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import pytest
from bs4 import BeautifulSoup
from backend.app.models.database import db
from backend.app.models.entities import UserRole
from backend.app.services.hospital_registration import submit_application, review_application
from tests.test_staff_verification import EVIDENCE


def application(**changes):
    data = dict(kind='hospital',name='Test Rural Hospital',code='RURAL-TEST',
        registration_number='TEST-REG-321',address='10 Example Road',district='Pune',
        state='Maharashtra',phone='02012345678',latitude='18.52',longitude='73.85',
        total_icu='4',total_general='20',contact_role='Hospital manager',contact_phone='9876543210')
    return dict(data, **changes)


def ids():
    return db.get_user_by_username('patient1').id, db.get_user_by_username('admin').id


def approve(data=None):
    applicant, admin = ids()
    app_id = submit_application(applicant, data or application())
    review_application(app_id,admin,'approved','Management authorization checked.',True,**EVIDENCE)
    return db.get_user_by_id(applicant).hospital_id


def test_public_can_start_but_cannot_self_elevate(client):
    assert client.get('/hospital-registration').status_code == 200
    response = client.post('/hospital-registration',data=application(role='superadmin'),follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'].startswith('/login')
    response = client.post('/register',data=dict(username='newstaff',email='new@example.test',
        full_name='Test Staff',password='New-test-password-123',intent='hospital',role='superadmin',hospital_id=1),follow_redirects=False)
    assert response.headers['location'] == '/hospital-registration'
    user = db.get_user_by_username('newstaff')
    assert user.role == UserRole.CITIZEN and user.hospital_id is None
    assert client.get('/admin').status_code == 403


def test_pending_then_atomic_approval_and_private_contact(citizen_client,admin_client,client):
    response=citizen_client.post('/hospital-registration',data=application())
    assert response.status_code == 200 and 'Awaiting superadmin review' in response.text
    applicant,admin=ids()
    assert db.get_user_by_id(applicant).role == UserRole.CITIZEN
    assert citizen_client.get('/admin').status_code == 403
    with db.get_connection() as conn:
        row=conn.execute('SELECT * FROM hospital_applications').fetchone()
        count=conn.execute('SELECT COUNT(*) FROM hospitals').fetchone()[0]
    assert count==10
    assert admin_client.post(f'/admin/registrations/{row["id"]}/review',data={
        'decision':'approved','note':'Identity and staff authority checked.','verified':'true',**EVIDENCE}).status_code==200
    user=db.get_user_by_id(applicant)
    assert user.role==UserRole.HOSPITAL_ADMIN and user.hospital_id is not None
    hospital=db.get_hospital_by_id(user.hospital_id)
    assert hospital.bed_status.total_icu_beds==4
    assert not hospital.bed_status.is_usable and hospital.rating is None
    assert hospital.email is None  # Private applicant email is not a public hospital contact.
    public=client.get(f'/api/v1/hospitals/{hospital.id}').text
    assert 'TEST-REG-321' not in public and '9876543210' not in public and 'password' not in public
    assert client.get('/routine?q=Test+Rural').status_code==200
    assert 'Identity reviewed' in client.get('/routine?q=Test+Rural').text
    assert 'Current bed availability' not in public
    # The existing applicant session reads the new assignment from the database.
    assert citizen_client.get('/admin').status_code==200
    assert citizen_client.get('/admin/registrations').status_code==403
    assert citizen_client.post('/api/v1/hospitals/1/beds',json={'available_icu_beds':1}).status_code==403
    update=citizen_client.post('/admin/update-beds',data={'hospital_id':hospital.id,
        'available_icu':0,'available_general':7,'total_icu':'','total_general':'',
        'oxygen_available':'true','ventilator_available':'false'})
    assert update.status_code==200
    bed=db.get_hospital_by_id(hospital.id).bed_status
    assert bed.is_usable and bed.data_source=='staff' and bed.available_icu_beds==0
    assert bed.oxygen_available and not bed.ventilator_available
    with db.get_connection() as conn:
        audit=conn.execute('SELECT * FROM bed_update_audit WHERE hospital_id=?',(hospital.id,)).fetchone()
    assert audit['actor_user_id']==applicant
    assert json.loads(audit['before_census'])['data_source']=='unknown'
    assert json.loads(audit['after_census'])['available_general_beds']==7
    assert hospital.id not in [h['id'] for h in client.get('/api/v1/hospitals?only_icu=true').json()]


def test_duplicate_pending_and_review_require_verification(citizen_client,admin_client):
    citizen_client.post('/hospital-registration',data=application())
    assert citizen_client.post('/hospital-registration',data=application()).status_code==400
    with db.get_connection() as conn:
        app_id=conn.execute('SELECT id FROM hospital_applications').fetchone()[0]
    admin_client.post(f'/admin/registrations/{app_id}/review',data={'decision':'approved','note':'Checked authority.'})
    assert db.get_user_by_id(ids()[0]).role==UserRole.CITIZEN
    admin_client.post(f'/admin/registrations/{app_id}/review',data={'decision':'rejected','note':'Please provide corrected location.'})
    assert 'Please provide corrected location.' in citizen_client.get('/hospital-registration').text
    assert db.get_user_by_id(ids()[0]).role==UserRole.CITIZEN
    assert citizen_client.post('/hospital-registration',data=application()).status_code==200


def test_staff_requests_get_only_assigned_hospital(citizen_client,admin_client,monkeypatch):
    from tests.test_staff_verification import setup_roster
    from backend.app.services import staff_verification as v
    _,uid=setup_roster()
    delivered=[]
    monkeypatch.setattr(v,'mail_ready',lambda:True)
    monkeypatch.setattr(v,'send_otp',lambda email,code:delivered.append(code))
    v.request_otp(uid,2,'EMP01','employee@example.test')
    v.confirm_otp(uid,delivered[0])
    citizen_client.post('/login',data={'username':'patient1','password':'citizen123'})
    hospital_id=2
    assert hospital_id==2
    response=citizen_client.post('/api/v1/hospitals/2/beds',json={'available_icu_beds':0,'available_general_beds':0})
    assert response.status_code==403  # Receptionists cannot change bed counts.
    assert db.get_user_by_id(ids()[0]).role==UserRole.RECEPTIONIST
    assert citizen_client.post('/admin/update-beds',data={'hospital_id':1,'available_icu':0,'available_general':0}).status_code==403
    page=BeautifulSoup(citizen_client.get('/admin').text,'html.parser')
    assert [x['value'] for x in page.select('select[name=hospital_id] option')]==['2']
    assert citizen_client.post('/admin/registrations/1/review',data={'decision':'approved','note':'Escalation attempt','verified':'true'}).status_code==403


@pytest.mark.parametrize('changes',[
    {'latitude':'nan'},{'latitude':'39'},{'longitude':'inf'},{'longitude':'67'},
    {'total_icu':'-1'},{'total_icu':'1.5'},{'total_general':'100001'},
    {'total_icu':'0','total_general':'0'},{'state':'Unknown'},
    {'code':'<script>'},{'contact_phone':'javascript:1'},{'phone':'invalid'},
    {'name':''},{'registration_number':'a'}, {'kind':'superadmin'},
])
def test_invalid_applications_leave_no_records(changes):
    with pytest.raises(ValueError):
        submit_application(ids()[0],application(**changes))
    with db.get_connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM hospital_applications').fetchone()[0]==0
    assert db.get_user_by_id(ids()[0]).role==UserRole.CITIZEN


def test_approval_concurrency_creates_one_hospital():
    applicant,admin=ids()
    app_id=submit_application(applicant,application())
    def decide(_):
        try:
            review_application(app_id,admin,'approved','Verified staff authority.',True,**EVIDENCE)
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(decide,range(2)))==[False,True]
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM hospitals WHERE code='RURAL-TEST'").fetchone()[0]==1


def test_duplicate_code_does_not_transfer_permissions():
    first=approve()
    other=db.create_user('other-staff','other@example.test','Test-other-password','Other Staff')
    with pytest.raises(ValueError,match='code is registered'):
        submit_application(other.id,application(code='rural-test'))
    assert db.get_user_by_id(other.id).role==UserRole.CITIZEN
    assert db.get_user_by_id(ids()[0]).hospital_id==first


def test_invalid_bed_counts_roll_back_without_audit(citizen_client):
    hospital=approve()
    response=citizen_client.post(f'/api/v1/hospitals/{hospital}/beds',json={'available_icu_beds':5,'available_general_beds':1})
    assert response.status_code==422
    assert not db.get_hospital_by_id(hospital).bed_status.is_usable
    with db.get_connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM bed_update_audit').fetchone()[0]==0


def test_public_refresh_markup_expiry_and_privacy(client, citizen_client):
    hospital=approve()
    db.update_bed_counts(hospital,2,7,oxygen_available=True,actor_user_id=ids()[0])
    for path,region in [('/', 'summary'),('/routine?only_icu=true','directory'),
                        (f'/hospitals/{hospital}','beds'),('/emergency?district=Pune','triage')]:
        response=(citizen_client if path == '/' else client).get(path)
        assert response.status_code==200
        soup=BeautifulSoup(response.text,'html.parser')
        block=soup.select_one(f'[data-availability-region={region}]')
        assert block and not block.select('form,input,textarea,script')
        assert soup.select_one('script[src^="/static/js/availability.js"]')
        assert 'TEST-REG-321' not in response.text
        assert response.headers['cache-control']=='no-store'
    page=BeautifulSoup(client.get(f'/map?hospital_id={hospital}').text,'html.parser')
    data=json.loads(page.select_one('#india-directory-data').text)
    row=next(h for h in data['hospitals'] if h['id']==hospital)
    assert row['available_icu_beds']==2 and row['census_valid_until']>datetime.now(timezone.utc).timestamp()
    assert row['data_source']=='staff'
    with db.get_connection() as conn:
        conn.execute('UPDATE bed_status SET last_updated=? WHERE hospital_id=?',
            ((datetime.now(timezone.utc)-timedelta(hours=2)).isoformat(),hospital))
    page=client.get(f'/hospitals/{hospital}').text
    assert 'Current occupancy unknown' in page and 'data-bed-expires=' not in page
    directory=client.get('/routine?q=Test+Rural').text
    assert 'current availability unknown' in directory and 'O₂ Ready' not in directory
    assert hospital not in [h['id'] for h in client.get('/api/v1/hospitals?only_icu=true').json()]


def test_applicants_cannot_view_each_others_applications(citizen_client,client):
    citizen_client.post('/hospital-registration',data=application())
    client.post('/register',data={'username':'separate','email':'separate@example.test','full_name':'Separate User','password':'Separate-password-123'})
    assert 'TEST-REG-321' not in client.get('/hospital-registration').text
    assert 'Test Rural Hospital' not in client.get('/hospital-registration').text
    assert client.get('/admin/registrations').status_code==403


def test_cross_origin_application_is_rejected(citizen_client):
    response=citizen_client.post('/hospital-registration',data=application(),headers={'origin':'https://unrelated.example'})
    assert response.status_code==403


def test_schema_upgrade_is_repeatable_and_preserves_users():
    before=db.get_user_by_username('patient1')
    db._init_database()
    db._init_database()
    after=db.get_user_by_username('patient1')
    assert after==before


def test_unrated_new_hospital_does_not_break_district_analytics(client):
    approve()
    response=client.get('/api/v1/analytics/districts')
    assert response.status_code==200
    pune=next(row for row in response.json() if row['district']=='Pune')
    assert pune['avg_rating'] is None and pune['hospital_count']==1


def test_registration_without_coordinates(citizen_client, admin_client):
    page = BeautifulSoup(citizen_client.get('/hospital-registration').text, 'html.parser')
    assert not page.select('input[name=latitude], input[name=longitude]')
    data = application()
    data.pop('latitude')
    data.pop('longitude')
    assert citizen_client.post('/hospital-registration', data=data).status_code == 200
    with db.get_connection() as conn:
        app_id = conn.execute('SELECT id FROM hospital_applications').fetchone()[0]
    applicant, admin = ids()
    with pytest.raises(ValueError, match='location'):
        review_application(app_id, admin, 'approved', 'Authority verified.', True)
    assert db.get_user_by_id(applicant).role == UserRole.CITIZEN
    response = admin_client.post(f'/admin/registrations/{app_id}/review', data={
        'decision': 'approved', 'note': 'Location and authority verified.', 'verified': 'true',
        'latitude': '18.52', 'longitude': '73.85', **EVIDENCE})
    assert response.status_code == 200
    hospital = db.get_hospital_by_id(db.get_user_by_id(applicant).hospital_id)
    assert hospital.latitude == 18.52 and hospital.longitude == 73.85
