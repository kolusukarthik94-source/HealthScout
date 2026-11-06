from urllib.parse import urlsplit,parse_qs
from bs4 import BeautifulSoup
import pytest
from backend.app.models.database import db
from backend.app.services.haversine import HaversineEngine

@pytest.mark.parametrize('path',['/emergency','/api/v1/emergency'])
@pytest.mark.parametrize('query',['lat=999&lon=78','lat=17&lon=181','lat=nan&lon=78','lat=17&lon=inf','lat=17','lon=78'])
def test_invalid_location_never_masquerades_as_gps(client,path,query):
    assert client.get(path+'?'+query).status_code==422

def test_gps_calculates_distance_time_and_order_in_same_request(client):
    lat,lon=16.3067,80.4365
    response=client.get(f'/api/v1/emergency?lat={lat}&lon={lon}&district=Hyderabad&limit=4')
    assert response.status_code==200
    rows=response.json();assert rows
    assert [r['distance_km'] for r in rows]==sorted(r['distance_km'] for r in rows)
    for row in rows:
        h=db.get_hospital_by_id(row['hospital']['id'])
        distance=HaversineEngine.calculate_distance(lat,lon,h.latitude,h.longitude)
        assert row['distance_km']==pytest.approx(distance,abs=.15)
        assert row['eta_minutes']==HaversineEngine.estimate_eta_minutes(row['distance_km'])
        assert parse_qs(urlsplit(row['google_maps_url']).query)['origin']==[f'{lat},{lon}']

def test_gps_origin_survives_equipment_changes_and_reset(client):
    soup=BeautifulSoup(client.get('/emergency?lat=17.385&lon=78.4867&accuracy=1200&oxygen_only=1').text,'html.parser')
    assert 'approximate location' in soup.select_one('#geoStatus').text
    form=soup.select_one('#emergencyFilterForm')
    assert form.select_one('input[name=lat]')['value']=='17.385'
    reset=next(a for a in form.select('a') if a.text.strip()=='Reset Filters')
    query=parse_qs(urlsplit(reset['href']).query)
    assert query['lat']==['17.385'] and query['accuracy']==['1200.0'] and 'oxygen_only' not in query
    assert soup.select_one('#emergencyGpsButton')
    assert soup.select_one('#geoStatus')['role']=='status'
    assert 'not live traffic' in soup.text


def test_other_listed_district_uses_its_own_location(client):
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET district='Chennai', state='Tamil Nadu', latitude=13.0827, longitude=80.2707 WHERE id=1")
    response = client.get('/api/v1/emergency?district=Chennai')
    assert response.status_code == 200
    rows = response.json()
    assert rows[0]['hospital']['id'] == 1
    assert rows[0]['distance_km'] == 0
    origin = parse_qs(urlsplit(rows[0]['google_maps_url']).query)['origin'][0]
    assert tuple(map(float, origin.split(','))) == pytest.approx((13.0827, 80.2707))
    page = BeautifulSoup(client.get('/emergency?district=Chennai').text, 'html.parser')
    assert 'approximate district reference point' in page.select_one('#geoStatus').text


def test_other_district_contact_fallback_keeps_same_origin(client):
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET district='Chennai', state='Tamil Nadu', latitude=13.0827, longitude=80.2707 WHERE id=1")
        conn.execute("UPDATE bed_status SET last_updated='2000-01-01T00:00:00+00:00'")
    page = BeautifulSoup(client.get('/emergency?district=Chennai').text, 'html.parser')
    card = page.select_one('.nearby-contact-card')
    assert 'Chennai' in card.text and '0.0 km' in card.text
    directions = card.select_one('a[href^="https://www.google.com/maps/dir/"]')['href']
    assert parse_qs(urlsplit(directions).query)['origin'] == ['13.0827,80.2707']


@pytest.mark.parametrize('path', ['/emergency', '/api/v1/emergency'])
def test_unknown_district_does_not_silently_search_default_city(client, path):
    response = client.get(path, params={'district': 'Unlisted district'})
    assert response.status_code == 422
    assert 'location' in response.json()['detail'].lower()
    assert client.get(path, params={'district': 'Unlisted district', 'lat': 13.0827, 'lon': 80.2707}).status_code == 200


@pytest.mark.parametrize('query', ['', '?district=', '?district=%20%20', '?oxygen_only=1'])
def test_api_requires_explicit_distance_origin(client, query):
    response = client.get('/api/v1/emergency' + query)
    assert response.status_code == 422
    assert 'latitude and longitude' in response.json()['detail']


def test_emergency_page_requires_explicit_origin(client):
    for url in ('/emergency', '/emergency?district=', '/emergency?oxygen_only=1'):
        page = BeautifulSoup(client.get(url).text, 'html.parser')
        assert 'Choose your location' in page.select_one('#emergency-results').text
        assert not page.select('.triage-card')
        assert page.select_one('#districtSelect option[selected]')['value'] == ''
        assert 'No location selected' in page.select_one('#geoStatus').text
