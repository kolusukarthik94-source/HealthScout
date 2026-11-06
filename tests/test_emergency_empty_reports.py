from bs4 import BeautifulSoup
from backend.app.models.database import db


def test_expired_bed_reports_still_show_distance_without_claiming_capacity(client):
    with db.get_connection() as conn:conn.execute("UPDATE bed_status SET last_updated='2000-01-01T00:00:00+00:00'")
    assert client.get('/api/v1/emergency?lat=16.3067&lon=80.4365').json()==[]
    page=BeautifulSoup(client.get('/emergency?lat=16.3067&lon=80.4365').text,'html.parser')
    cards=page.select('.nearby-contact-card');assert len(cards)==4
    assert 'Guntur' in cards[0].select_one('h3').text
    assert '0.0 km' in cards[0].text and 'Straight-line from device location' in cards[0].text and 'min estimate' not in cards[0].text
    assert all('Bed availability unconfirmed' in c.text for c in cards)
    assert 'ICU BEDS REPORTED OPEN' not in page.text


def test_fallback_does_not_turn_full_beds_into_unknown_or_available(client):
    with db.get_connection() as conn:conn.execute('UPDATE bed_status SET available_icu_beds=0')
    page=BeautifulSoup(client.get('/emergency?lat=16.3067&lon=80.4365').text,'html.parser')
    cards=page.select('.nearby-contact-card');assert cards
    assert all('no open ICU beds' in c.text for c in cards)
    assert 'ICU BEDS REPORTED OPEN' not in page.text


def test_equipment_requirements_remain_explicit_on_contact_fallback(client):
    with db.get_connection() as conn:conn.execute('UPDATE bed_status SET oxygen_available=0')
    page=BeautifulSoup(client.get('/emergency?lat=16.3067&lon=80.4365&oxygen_only=1').text,'html.parser')
    assert page.select('.nearby-contact-card')
    assert 'does not meet your equipment requirements' in page.text
    assert client.get('/api/v1/emergency?lat=16.3067&lon=80.4365&oxygen_only=1').json()==[]


def test_current_matches_do_not_mix_with_contact_fallback(client):
    page=BeautifulSoup(client.get('/emergency?lat=16.3067&lon=80.4365').text,'html.parser')
    assert page.select('.triage-card') and not page.select('.nearby-contact-card')
