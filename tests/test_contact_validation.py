import json
from pathlib import Path
import pytest
from bs4 import BeautifulSoup
from backend.utils.contact_validation import validate_name, validate_email, normalize_phone
from backend.app.models.database import db

CASES=json.loads(Path(__file__).with_name('contact_cases.json').read_text(encoding='utf-8'))

@pytest.mark.parametrize('case',CASES)
def test_contact_rules(case):
    kind=case['kind']
    validate=validate_name if kind=='name' else validate_email if kind=='email' else lambda value:normalize_phone(value,hospital=kind=='hospital-phone')
    if 'expected' in case:assert validate(case['value'])==case['expected']
    else:
        with pytest.raises(ValueError):validate(case['value'])

@pytest.mark.parametrize('field,value',[('full_name','Ravi123'),('full_name','  '),('email','a..b@example.com'),('email','a@example-.com')])
def test_invalid_registration_never_creates_account(client,field,value):
    data=dict(username='invalid_contact',full_name='Test Person',email='person@example.test',password='Synthetic-long-password')
    response=client.post('/register',data=data|{field:value})
    assert response.status_code==400
    assert db.get_user_by_username('invalid_contact') is None

@pytest.mark.parametrize('field,value',[('patient_name','Ravi123'),('patient_phone','1234567890'),('patient_email','a..b@example.com')])
def test_invalid_api_booking_rejected_without_write(citizen_client,field,value):
    with db.get_connection() as conn:before=conn.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]
    response=citizen_client.post('/api/v1/appointments',json=dict(hospital_id=1,doctor_id=1,patient_name='Test Person',patient_phone='9876543210',patient_email='person@example.test',appointment_date='2099-01-05',time_slot='10:00 AM - 11:00 AM',reason='Synthetic visit')|{field:value})
    assert response.status_code==422
    assert {'patient_name':'Patient name','patient_phone':'mobile number','patient_email':'email address'}[field] in response.json()['detail']
    with db.get_connection() as conn:assert conn.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]==before

def test_contact_fields_have_browser_guidance(client,citizen_client):
    for session,path,selectors in [(client,'/register',{'full_name':'name','email':'email'}),(citizen_client,'/hospitals/1',{'patient_name':'name','patient_phone':'mobile'}),(citizen_client,'/hospital-registration',{'phone':'hospital-phone','contact_phone':'mobile'})]:
        soup=BeautifulSoup(session.get(path).text,'html.parser')
        for field,kind in selectors.items():assert soup.select_one(f'input[name="{field}"]')['data-validate']==kind
        assert soup.select_one('script[src^="/static/js/contact-validation.js"]')

def test_optional_email_remains_optional_and_lengths_are_bounded():
    assert validate_email('',required=False) is None
    with pytest.raises(ValueError):validate_email('a'*65+'@example.com')
    with pytest.raises(ValueError):validate_name('a'*121)
    with pytest.raises(ValueError):validate_name('a'*101,maximum=100)
