"""Cross-role flows rendered by the same endpoints used for live page refreshes."""
import time
from bs4 import BeautifulSoup
from backend.app.models.database import db
from backend.app.models.entities import UserRole
from tests.dates import future_monday
from tests.test_operations import user, signed_in, revision


def request_visit(client, slot='10:00 AM - 11:00 AM'):
    return client.post('/api/v1/appointments', json=dict(hospital_id=1,doctor_id=1,
        patient_name='Synthetic Patient',patient_phone='9000000000',patient_email=None,
        appointment_date=future_monday(),time_slot=slot,reason='SYNTHETIC PRIVATE VISIT'))


def region(client,url,key):
    response=client.get(url,headers={'X-HealthScout-Live':'1'})
    assert response.status_code==200
    assert response.headers['cache-control']=='no-store'
    assert response.headers['x-healthscout-viewer']
    soup=BeautifulSoup(response.text,'html.parser')
    assert soup.body['data-live-viewer']==response.headers['x-healthscout-viewer']
    return soup.select_one(f'[data-live-region="{key}"]')


def test_booking_confirmation_cancellation_round_trip(citizen_client):
    receptionist=user('live.reception',UserRole.RECEPTIONIST)
    bed_before=db.get_hospital_by_id(1).bed_status.model_dump()
    response=request_visit(citizen_client);assert response.status_code==200
    record=response.json();identifier=record['id'];assert record['status']=='pending'
    slot_url=f"/api/v1/doctors/1/slots?date={future_monday()}"
    assert record['time_slot'] not in citizen_client.get(slot_url).json()['slots']
    assert request_visit(citizen_client).status_code==422
    assert region(citizen_client,'/my-bookings','booking-list').select_one('[data-booking-progress]')['data-booking-progress']=='pending'
    with signed_in(receptionist) as staff:
        assert 'SYNTHETIC PRIVATE VISIT' in region(staff,'/admin/workspace?hospital_id=1&tab=appointments','staff-bookings').text
        assert staff.post(f'/admin/appointments/{identifier}/status',data={'status':'confirmed'}).status_code==200
    for url,key in [('/my-bookings','booking-list'),(f'/appointments/{identifier}/slip','pass'),(f'/hospitals/1?booked=1&app_id={identifier}','receipt')]:
        assert region(citizen_client,url,key).select_one('[data-booking-progress]')['data-booking-progress']=='confirmed'
    assert 'confirmed this appointment' in region(citizen_client,'/notifications','notifications').text
    assert citizen_client.post(f'/appointments/{identifier}/cancel').status_code==200
    assert record['time_slot'] in citizen_client.get(slot_url).json()['slots']
    assert 'VOID / CANCELLED' in region(citizen_client,f'/appointments/{identifier}/slip','pass').text
    assert db.get_hospital_by_id(1).bed_status.model_dump()==bed_before


def test_expiry_and_completed_are_rendered_from_database(citizen_client,admin_client):
    identifier=request_visit(citizen_client).json()['id']
    with db.get_connection() as conn:
        conn.execute('UPDATE appointments SET expires_at=? WHERE id=?',(int(time.time())-1,identifier))
    assert region(citizen_client,'/my-bookings','booking-list').select_one('[data-booking-progress]')['data-booking-progress']=='expired'
    assert admin_client.post(f'/admin/appointments/{identifier}/status',data={'status':'confirmed'}).status_code==409
    next_id=request_visit(citizen_client).json()['id']
    admin_client.post(f'/admin/appointments/{next_id}/status',data={'status':'confirmed'})
    admin_client.post(f'/admin/appointments/{next_id}/status',data={'status':'completed'})
    assert region(citizen_client,f'/appointments/{next_id}/slip','pass').select_one('[data-booking-progress]')['data-booking-progress']=='completed'


def test_live_refresh_does_not_widen_access(citizen_client,client):
    identifier=request_visit(citizen_client).json()['id']
    for role,hospital in [(UserRole.CITIZEN,None),(UserRole.BED_OPERATOR,1),(UserRole.RECEPTIONIST,2)]:
        account=user('live.'+role.value,role,hospital)
        with signed_in(account) as stranger:
            response=stranger.get('/my-bookings',headers={'X-HealthScout-Live':'1'})
            assert 'SYNTHETIC PRIVATE VISIT' not in response.text
            assert stranger.get(f'/appointments/{identifier}/slip').status_code==404
            assert stranger.get(f'/hospitals/1?booked=1&app_id={identifier}').status_code==404
    assert client.get('/my-bookings',follow_redirects=False).status_code==303
    original=citizen_client.get('/my-bookings').headers['x-healthscout-viewer']
    citizen_client.post('/logout')
    response=citizen_client.get('/my-bookings')
    assert response.headers.get('x-healthscout-viewer')!=original
    assert 'SYNTHETIC PRIVATE VISIT' not in response.text


def test_staff_bed_save_to_public_report_and_conflict(admin_client,client):
    old_revision=revision()
    payload={'hospital_id':1,'available_icu':5,'available_general':10,'expected_revision':old_revision}
    assert admin_client.post('/admin/update-beds',data=payload).status_code==200
    source=region(admin_client,'/admin/workspace?hospital_id=1&tab=beds','bed-summary')
    assert source.select_one('.ops-bed-counts strong').text=='5'
    public=BeautifulSoup(client.get('/hospitals/1?show_sample=true').text,'html.parser')
    assert public.select_one('.bed-metric-value strong').text=='5'
    # A concurrent update cannot be overwritten by the old form revision.
    assert admin_client.post('/admin/update-beds',data=payload|{'available_icu':2}).status_code==400
    assert db.get_hospital_by_id(1).bed_status.available_icu_beds==5
    assert 'Availability unknown' in client.get('/hospitals/1').text  # demo counts stay opt-in
    with db.get_connection() as conn:conn.execute("UPDATE bed_status SET last_updated='2000-01-01' WHERE hospital_id=1")
    public=BeautifulSoup(client.get('/hospitals/1?show_sample=true').text,'html.parser')
    assert public.select_one('.bed-metric-value strong').text=='Unknown'
