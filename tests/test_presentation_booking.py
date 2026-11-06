"""The presentation's optional email is available and saved through the browser form."""
import pytest
from bs4 import BeautifulSoup
from backend.app.models.database import db
from tests.dates import future_monday

@pytest.mark.parametrize('email', ['', 'Audit@example.test'])
def test_browser_booking_accepts_optional_email(citizen_client, email):
    page=BeautifulSoup(citizen_client.get('/hospitals/1').text,'html.parser')
    field=page.select_one('#appointmentModal input[name=patient_email]')
    assert field and field['type']=='email' and not field.has_attr('required')
    response=citizen_client.post('/appointments',data=dict(
        hospital_id=1,doctor_id=1,patient_name='Synthetic Patient',patient_phone='9000000000',
        patient_email=email,appointment_date=future_monday(),time_slot='10:00 AM - 11:00 AM',
        reason='Synthetic presentation check'),follow_redirects=False)
    assert response.status_code==303 and 'booked=1' in response.headers['location']
    with db.get_connection() as conn:
        saved=conn.execute('SELECT patient_email FROM appointments ORDER BY id DESC LIMIT 1').fetchone()[0]
    assert (saved or '') == email.lower()
