"""Render regressions for controls and labels that previously misled users."""
from bs4 import BeautifulSoup
from backend.app.models.database import db
from tests.dates import future_monday


def test_quoted_hospital_name_is_preserved_without_inline_code(client):
    response = client.get('/hospitals/9')
    assert response.status_code == 200
    page = BeautifulSoup(response.text, 'html.parser')
    button = page.select_one('[data-book-appointment]')
    assert button is not None
    assert "Nizam's" in button['data-hospital-name']
    assert button.get('onclick') is None
    assert 'Sign In to Book' in button.get_text()


def test_emergency_details_links_reach_hospital_pages(client):
    response = client.get('/emergency?district=Hyderabad')
    page = BeautifulSoup(response.text, 'html.parser')
    links = [a['href'] for a in page.select('a[href]') if a.get_text(strip=True).endswith('Details')]
    assert links
    for href in links:
        assert client.get(href).status_code == 200


def test_stale_beds_are_displayed_as_unknown(client):
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET last_updated='2000-01-01 00:00:00' WHERE hospital_id=1")
    response = client.get('/hospitals/1')
    assert response.status_code == 200
    page = BeautifulSoup(response.text, 'html.parser')
    assert 'outdated' in page.get_text().lower()
    assert 'Unknown' in page.get_text()
    oxygen = page.select_one('[data-support=oxygen] strong')
    ventilator = page.select_one('[data-support=ventilator] strong')
    assert oxygen.get_text(strip=True) == 'Unknown'
    assert ventilator.get_text(strip=True) == 'Unknown'
    assert 'Last Reported ICU Occupancy' not in response.text
    assert 'Last Reported Ward Occupancy' not in response.text
    directory = client.get('/routine')
    assert 'current availability unknown' in directory.text


def test_citizen_navigation_has_no_staff_controls(citizen_client):
    response = citizen_client.get('/routine')
    page = BeautifulSoup(response.text, 'html.parser')
    assert not page.select('a[href="/admin"]')
    assert not page.select('a[href="/settings"]')
    assert not page.select('a[href="/api/v1/export/appointments/csv"]')


def test_offline_shell_is_public_and_has_no_patient_content(client):
    shell = client.get('/static/offline.html')
    assert shell.status_code == 200
    assert 'Your hospital directory.' in shell.text
    assert 'Nothing is queued or submitted' in shell.text
    assert 'patient_name' not in shell.text
    worker = client.get('/service-worker.js')
    assert worker.status_code == 200
    assert 'javascript' in worker.headers['content-type']


def test_owned_pending_and_cancelled_records_show_actual_state_and_fee(citizen_client):
    with db.get_connection() as conn:
        conn.execute("UPDATE doctors SET consultation_fee=1234 WHERE id=1")
    from datetime import date, timedelta
    owner = db.get_user_by_username('patient1')
    appointment = db.create_appointment(
        hospital_id=1, doctor_id=1, patient_name='Synthetic UI Patient',
        patient_phone='9000000000', patient_email=None,
        appointment_date=future_monday(),
        time_slot='10:00 AM - 11:00 AM', reason='Synthetic test',
        user_id=owner.id, consultation_fee=1234.0,
    )
    with db.get_connection() as conn:
        conn.execute("UPDATE doctors SET consultation_fee=999 WHERE id=1")
    page = citizen_client.get('/my-bookings')
    assert page.status_code == 200
    assert 'PENDING' in page.text
    assert 'CONFIRMED' not in page.text
    slip = citizen_client.get(f'/appointments/{appointment.id}/slip')
    assert slip.status_code == 200
    assert '1234' in slip.text
    assert 'PENDING' in slip.text
    saved = citizen_client.get(f'/hospitals/1?booked=1&app_id={appointment.id}')
    assert saved.status_code == 200
    assert 'No SMS or WhatsApp message was sent automatically' in saved.text
    db.update_appointment_status(appointment.id, 'cancelled')
    cancelled = citizen_client.get(f'/appointments/{appointment.id}/slip')
    assert cancelled.status_code == 200
    assert 'CANCELLED' in cancelled.text
    bookings = BeautifulSoup(citizen_client.get('/my-bookings').text, 'html.parser')
    assert not bookings.select(f'form[action="/appointments/{appointment.id}/cancel"]')


def test_staff_status_choices_follow_current_state(admin_client):
    from datetime import date, timedelta
    owner = db.get_user_by_username('patient1')
    appointment = db.create_appointment(
        hospital_id=1, doctor_id=1, patient_name='Synthetic UI Patient',
        patient_phone='9000000000', patient_email=None,
        appointment_date=future_monday(),
        time_slot='10:00 AM - 11:00 AM', reason='Synthetic test', user_id=owner.id,
    )
    path = f'/admin/appointments/{appointment.id}/status'
    page = BeautifulSoup(admin_client.get('/admin?tab=appointments&hospital_id=1').text, 'html.parser')
    assert [option['value'] for option in page.select(f'form[action="{path}"] option')] == ['confirmed','cancelled']
    db.update_appointment_status(appointment.id,'confirmed')
    page = BeautifulSoup(admin_client.get('/admin?tab=appointments&hospital_id=1').text, 'html.parser')
    assert [option['value'] for option in page.select(f'form[action="{path}"] option')] == ['completed','cancelled']
    db.update_appointment_status(appointment.id,'completed')
    page = BeautifulSoup(admin_client.get('/admin?tab=appointments&hospital_id=1').text, 'html.parser')
    assert not page.select(f'form[action="{path}"]')


def test_gateway_all_stale_reports_show_unknown_not_zero_capacity(citizen_client):
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET last_updated='2000-01-01 00:00:00'")
    response = citizen_client.get('/')
    assert response.status_code == 200
    summary = BeautifulSoup(response.text, 'html.parser').select_one('#icu-availability-summary')
    assert summary.select_one('strong').get_text(strip=True) == 'Select a hospital to view bed reports'
    assert 'Availability unknown' in summary.get_text()


def test_gateway_does_not_show_counts_before_selecting_a_hospital(citizen_client):
    from datetime import datetime, timezone
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET data_source='unknown'")
        conn.execute("UPDATE bed_status SET data_source='staff', available_icu_beds=4, last_updated=? WHERE hospital_id=1",
                     (datetime.now(timezone.utc).isoformat(),))
    response = citizen_client.get('/')
    assert response.status_code == 200
    summary = BeautifulSoup(response.text, 'html.parser').select_one('#icu-availability-summary')
    assert summary.select_one('strong').get_text(strip=True) == 'Select a hospital to view bed reports'
    assert '4' not in summary.get_text()
