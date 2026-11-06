"""Normal patient searches exclude samples; identity is not a quality guarantee."""
import pytest
from backend.config import config
from backend.app.models.database import db
from backend.app.services.india_discovery import DiscoveryError
from backend.app.services.public_directory import nearby_reviewed
from tests.test_india_discovery import catalogue

@pytest.fixture
def normal_directory():
    previous=config.SHOW_DEMO_DIRECTORY
    object.__setattr__(config,'SHOW_DEMO_DIRECTORY',False)
    try:yield
    finally:object.__setattr__(config,'SHOW_DEMO_DIRECTORY',previous)


def reviewed_hospital():
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET is_verified=1,name='Reviewed test hospital',latitude=13.12,longitude=80.27 WHERE id=1")
        conn.execute("UPDATE bed_status SET data_source='unknown',last_updated='unknown' WHERE hospital_id=1")


def test_samples_hidden_from_normal_patient_surfaces(client,normal_directory):
    assert client.get('/api/v1/hospitals').json()==[]
    assert 'Apollo Hospitals' not in client.get('/routine').text
    assert client.get('/hospitals/1?show_sample=true').status_code==404
    assert client.get('/api/v1/hospitals/1').status_code==404
    assert client.get('/api/v1/doctors/1/slots?date=2030-10-28').status_code==404
    assert client.get('/api/v1/analytics/kpis').json()['total_hospitals']==0
    assert len(client.get('/api/v1/export/csv').text.strip().splitlines())==1
    assert client.get('/map?hospital_id=1').status_code==404
    from backend.app.services.live_reports import snapshot
    assert snapshot(include_demo=True)['choices']['hospitals']==[]


def test_reviewed_directory_has_no_unsubstantiated_rating(client,normal_directory):
    reviewed_hospital()
    rows=client.get('/api/v1/hospitals').json()
    assert len(rows)==1 and rows[0]['rating'] is None
    assert client.get('/api/v1/hospitals/1').json()['rating'] is None
    page=client.get('/routine').text
    assert 'Reviewed test hospital' in page and 'Highest Rated' not in page
    assert 'Clinical quality not independently assessed' in client.get('/hospitals/1').text
    assert client.get('/api/v1/analytics/districts').json()[0]['avg_rating'] is None


def test_nearby_defaults_to_reviewed_and_public_is_explicit(client,monkeypatch,catalogue,normal_directory):
    from backend.app.api import routes
    monkeypatch.setattr(routes,'india_discovery',catalogue)
    data={'latitude':13.0827,'longitude':80.2707,'radius_km':50}
    assert client.post('/api/v1/india/nearby',json=data).json()['hospitals']==[]
    reviewed_hospital()
    response=client.post('/api/v1/india/nearby',json=data).json()
    assert [h['id'] for h in response['hospitals']]==['healthscout/1']
    assert response['hospitals'][0]['clinical_quality_verified'] is False
    # A nearer public map listing cannot outrank a reviewed hospital.
    all_rows=client.post('/api/v1/india/nearby',json=data|{'verified_only':False}).json()['hospitals']
    assert all_rows[0]['id']=='healthscout/1'
    assert len(all_rows)>1 and all_rows[1]['identity_reviewed'] is False
    assert all(h['available_icu_beds'] is None for h in all_rows)
    assert all_rows[0]['specialties']


def test_reviewed_gps_works_without_public_catalogue(client,monkeypatch,normal_directory):
    from backend.app.api import routes
    reviewed_hospital()
    def unavailable(*args):
        raise DiscoveryError('Catalogue unavailable',503)
    monkeypatch.setattr(routes.india_discovery,'hospitals_near_coordinates',unavailable)
    data={'latitude':13.0827,'longitude':80.2707,'radius_km':2}
    assert client.post('/api/v1/india/nearby',json=data).json()['hospitals']==[]
    response=client.post('/api/v1/india/nearby',json=data|{'radius_km':50})
    assert response.status_code==200
    assert response.json()['hospitals'][0]['id']=='healthscout/1'
    assert client.post('/api/v1/india/nearby',json=data|{'verified_only':False}).status_code==503


def test_distance_then_services_break_ties(client,normal_directory):
    reviewed_hospital()
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET is_verified=1,latitude=13.12,longitude=80.27 WHERE id=2")
        conn.execute("UPDATE bed_status SET data_source='unknown',last_updated='unknown' WHERE hospital_id=2")
        conn.execute('UPDATE doctors SET is_active=0 WHERE hospital_id=2')
    payload=dict(place=dict(latitude=13.0827,longitude=80.2707),radius_km=50,hospitals=[],total_matches=0)
    assert [h['id'] for h in nearby_reviewed(payload)['hospitals']]==['healthscout/1','healthscout/2']
    with db.get_connection() as conn:
        conn.execute('UPDATE hospitals SET latitude=13.083 WHERE id=2')
    assert [h['id'] for h in nearby_reviewed(payload)['hospitals']]==['healthscout/2','healthscout/1']


@pytest.mark.parametrize('radius',[2,3,6,10,25,50])
def test_full_radius_range(catalogue,radius):
    result=catalogue.hospitals_near(1,radius)
    assert result['radius_km']==radius
    assert all(row['distance_km']<=radius for row in result['hospitals'])

@pytest.mark.parametrize('radius',[1,51,True,2.5,'20'])
def test_invalid_service_radius(catalogue,radius):
    with pytest.raises(DiscoveryError):catalogue.hospitals_near(1,radius)


def test_radius_controls_and_gps_remain_available(client):
    from bs4 import BeautifulSoup
    for url,selector in [('/map','#india-radius'),('/emergency?locate=1','#emergencyLiveRadius')]:
        page=BeautifulSoup(client.get(url).text,'html.parser')
        values=[int(option['value']) for option in page.select(selector+' option')]
        assert min(values)==2 and max(values)==50
        assert page.select_one(selector+' option[selected]')['value']=='10'
    page=client.get('/emergency?locate=1').text
    assert 'Use my live location' in page and 'emergencyVerifiedOnly' in page
    assert 'Use my live location' in client.get('/map').text


def test_obvious_public_catalogue_errors_are_not_hospitals(catalogue):
    from backend.app.services.india_discovery import usable_public_name
    assert not usable_public_name('Unnamed hospital')
    assert not usable_public_name('Commissioner of Police office, Greater chennai Police')
    assert usable_public_name('Police Hospital')
    import sqlite3
    with sqlite3.connect(catalogue.catalog_path) as connection:
        connection.execute("UPDATE hospitals SET name='Unnamed hospital' WHERE id='node/9'")
        connection.execute("UPDATE hospitals SET name='Commissioner of Police office' WHERE id='node/12'")
        connection.commit()
    result=catalogue.hospitals_near(1,5)
    assert result['hospitals']==[] and result['total_matches']==0
