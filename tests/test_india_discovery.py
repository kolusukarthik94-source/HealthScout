"""Public nationwide locations remain separate from patient and bed records."""
import io
import json
import sqlite3
import struct
from pathlib import Path

from bs4 import BeautifulSoup
import pytest
import requests

from backend.app.services.india_discovery import (
    IndiaDiscovery, DiscoveryError, STATES, UNION_TERRITORIES, canonical_state,
    safe_phone, safe_website,
)
from scripts.build_india_catalog import name_key, shapefile_points


@pytest.fixture
def catalogue(tmp_path):
    path = tmp_path / 'public.sqlite'
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE places(id INTEGER PRIMARY KEY,name TEXT,state TEXT,district TEXT,
                latitude REAL,longitude REAL,population INTEGER);
            CREATE TABLE place_names(name TEXT,place_id INTEGER,PRIMARY KEY(name,place_id));
            CREATE TABLE hospitals(id TEXT PRIMARY KEY,name TEXT,latitude REAL,longitude REAL,
                address TEXT,phone TEXT,website TEXT,source_url TEXT);
        """)
        db.executemany('INSERT INTO places VALUES (?,?,?,?,?,?,?)', [
            (1,'Chennai','Tamil Nadu','Chennai',13.0827,80.2707,1000),
            (2,'Chennai suburb','Tamil Nadu','Chennai',13.09,80.28,2000),
            (3,'Chennai','Kerala','Example district',10.0,76.0,100),
        ])
        db.executemany('INSERT INTO place_names VALUES (?,?)', [
            ('chennai',1),('chennai suburb',2),('chennai',3),(name_key('चेन्नई'),1),('madras',1)
        ])
        db.execute("INSERT INTO metadata VALUES ('hospital_snapshot','2026-10-25T03:37:22+00:00')")
        db.executemany('INSERT INTO hospitals VALUES (?,?,?,?,?,?,?,?)', [
            ('node/9','Near hospital',13.083,80.271,'Public street','+91 (44) 1234-5678','https://example.org','ignored'),
            ('way/10','Far hospital',13.15,80.27,'','','','ignored'),
            ('node/11','Outside radius',13.4,80.27,'','','','ignored'),
            ('node/12','Unsafe links',13.084,80.27,'','<script>','javascript:alert(1)','https://evil.example'),
            ('invalid/1','Invalid identifier',13.084,80.27,'','','','ignored'),
        ])
    return IndiaDiscovery(path)


def test_all_states_and_territories_are_available():
    assert len(STATES) == 28 and len(UNION_TERRITORIES) == 8
    assert len(set(STATES + UNION_TERRITORIES)) == 36
    assert all(canonical_state(name) == name for name in STATES + UNION_TERRITORIES)


@pytest.mark.parametrize('alias, expected', [
    ('NCT','Delhi'),('Orissa','Odisha'),('Pondicherry','Puducherry'),
    ('Jammu & Kashmir','Jammu and Kashmir'),('Daman and Diu','Dadra and Nagar Haveli and Daman and Diu'),
])
def test_state_aliases(alias, expected):
    assert canonical_state(alias) == expected


def test_exact_places_precede_prefixes_and_state_filter_preserves_ambiguity(catalogue):
    assert [p['id'] for p in catalogue.search_places('Chennai')] == [1,3,2]
    assert [p['id'] for p in catalogue.search_places('Chennai','Tamil Nadu')] == [1,2]
    assert catalogue.search_places('Chennai','Kerala')[0]['district'] == 'Example district'
    assert catalogue.search_places('Unknown town') == []


def test_alternate_names_and_indian_scripts_search_locally(catalogue, monkeypatch):
    monkeypatch.setattr(requests,'request',lambda *a,**k: pytest.fail('Unexpected network request'))
    assert catalogue.search_places('चेन्नई','Tamil Nadu')[0]['id'] == 1
    assert catalogue.search_places('  MADRAS  ')[0]['name'] == 'Chennai'
    assert catalogue.hospitals_near(1)['hospitals']


@pytest.mark.parametrize('city', ['x','Chennai;out;','<script>','A'*101,'12.34,56.78',"a' OR 1=1--"])
def test_invalid_city_rejected(catalogue, city):
    with pytest.raises(DiscoveryError) as error:
        catalogue.search_places(city)
    assert error.value.status_code == 422


def test_unknown_state_rejected(catalogue):
    with pytest.raises(DiscoveryError) as error:
        catalogue.search_places('Chennai','Atlantis')
    assert error.value.status_code == 422


def test_hospitals_sorted_by_distance_and_radius_has_real_effect(catalogue):
    assert [r['id'] for r in catalogue.hospitals_near(1,5)['hospitals']] == ['node/9','node/12']
    result = catalogue.hospitals_near(1,10)
    assert [r['id'] for r in result['hospitals']] == ['node/9','node/12','way/10']
    assert result['total_matches'] == 3 and not result['truncated']
    assert result['snapshot_date'].startswith('2026-10-25')
    assert all(r['available_icu_beds'] is None and r['available_general_beds'] is None
               and r['booking_available'] is False for r in result['hospitals'])
    assert result['hospitals'][0]['phone'] == '+914412345678'
    assert result['hospitals'][1]['website'] is None and result['hospitals'][1]['phone'] is None
    assert result['hospitals'][1]['source_url'] == 'https://www.openstreetmap.org/node/12'


def test_large_result_set_caps_nearest_results_and_reports_total(catalogue):
    with sqlite3.connect(catalogue.catalog_path) as db:
        db.executemany('INSERT INTO hospitals VALUES (?,?,?,?,?,?,?,?)', [
            (f'node/{i}',f'Public hospital {i}',13.084+i/1000000,80.27,'','','','') for i in range(100,310)
        ])
    result = catalogue.hospitals_near(1,5)
    assert result['truncated'] and result['total_matches'] == 212
    assert len(result['hospitals']) == 200
    assert result['hospitals'][0]['id'] == 'node/9'


@pytest.mark.parametrize('identifier,radius,status', [(99999,10,409),(1,999,422)])
def test_unknown_places_and_invalid_radii_fail(catalogue,identifier,radius,status):
    with pytest.raises(DiscoveryError) as error:
        catalogue.hospitals_near(identifier,radius)
    assert error.value.status_code == status


def test_corrupt_place_coordinates_fail(catalogue):
    with sqlite3.connect(catalogue.catalog_path) as db:
        db.execute('UPDATE places SET latitude=90 WHERE id=1')
    with pytest.raises(DiscoveryError, match='coordinates'):
        catalogue.hospitals_near(1)


@pytest.mark.parametrize('corrupt', [False, True])
def test_missing_or_corrupt_catalogue_is_not_mistaken_for_no_results(tmp_path, corrupt):
    path = tmp_path/'missing.sqlite'
    if corrupt:
        path.write_text('invalid')
    with pytest.raises(DiscoveryError) as error:
        IndiaDiscovery(path).search_places('Chennai')
    assert error.value.status_code == 503
    assert path.exists() == corrupt


def test_catalogue_connection_cannot_write(catalogue):
    with pytest.raises(DiscoveryError):
        with catalogue.connection() as db:
            db.execute('DELETE FROM hospitals')
    assert catalogue.hospitals_near(1)['total_matches'] == 3


@pytest.mark.parametrize('value', ['javascript:alert(1)','https://[bad','file:///etc/passwd','https://user:password@example.org'])
def test_unsafe_websites_are_removed(value):
    assert safe_website(value) is None


def test_public_contact_formatting():
    assert safe_phone('+91 (44) 1234-5678') == '+914412345678'
    assert safe_phone('tel:bad') is None
    assert safe_website('https://example.org/hospital') == 'https://example.org/hospital'


def test_shapefile_campus_centroid_and_point_keep_record_alignment():
    header = bytearray(100)
    struct.pack_into('>I',header,0,9994)
    points = [(80.,13.),(80.02,13.),(80.02,13.02),(80.,13.02),(80.,13.)]
    polygon = struct.pack('<IddddIII',5,80.,13.,80.02,13.02,1,len(points),0)
    polygon += b''.join(struct.pack('<dd',*p) for p in points)
    shapes = [struct.pack('<Idd',1,80.1,13.1),struct.pack('<I',0),polygon]
    payload = bytes(header)+b''.join(struct.pack('>II',i+1,len(raw)//2)+raw for i,raw in enumerate(shapes))
    result = list(shapefile_points(io.BytesIO(payload)))
    assert result[0] == (80.1,13.1) and result[1] is None
    assert result[2] == pytest.approx((80.01,13.01),abs=1e-6)


def test_bundled_public_catalogue_covers_all_states_and_sample_cities():
    discovery = IndiaDiscovery()
    with discovery.connection() as db:
        assert {r[0] for r in db.execute('SELECT DISTINCT state FROM places')} == set(STATES+UNION_TERRITORIES)
        assert int(discovery.catalog_info()['hospital_count']) == db.execute('SELECT count(*) FROM hospitals').fetchone()[0]
    for city,state in [('Chennai','Tamil Nadu'),('Delhi','Delhi'),('Leh','Ladakh'),('Guwahati','Assam')]:
        place = discovery.search_places(city,state)[0]
        assert discovery.hospitals_near(place['id'])['total_matches'] > 0


def test_map_public_projection_and_all_state_options(client):
    response = client.get('/map')
    assert response.status_code == 200
    page = BeautifulSoup(response.text, 'html.parser')
    assert len(page.select('#india-state option')) == 37
    payload = json.loads(page.select_one('#india-directory-data').string)
    assert len(payload['hospitals']) == 10
    for row in payload['hospitals']:
        assert not any(key in row for key in ['patient_name', 'patient_phone', 'user_id', 'password_hash'])
    assert 'official sources' in page.get_text().lower()
    assert client.get('/map?hospital_id=999999').status_code == 404
    assert json.loads(BeautifulSoup(client.get('/map?hospital_id=1').text, 'html.parser').select_one('#india-directory-data').string)['focused_hospital'] == 1


def test_map_does_not_expose_stale_census(client):
    from backend.app.models.database import db
    with db.get_connection() as connection:
        connection.execute("UPDATE bed_status SET last_updated='2000-01-01' WHERE hospital_id=1")
    payload = json.loads(BeautifulSoup(client.get('/map').text, 'html.parser').select_one('#india-directory-data').string)
    row = next(row for row in payload['hospitals'] if row['id'] == 1)
    assert row['available_icu_beds'] is None and row['census_valid_until'] is None


def test_api_validation_and_catalogue_failures(client, monkeypatch):
    import backend.app.api.routes as routes
    def fail(*args, **kwargs): raise DiscoveryError('Catalogue unavailable; keep the data file with the project', 503)
    monkeypatch.setattr(routes.india_discovery, 'search_places', fail)
    assert client.get('/api/v1/india/places?city=x').status_code == 422
    response = client.get('/api/v1/india/places?city=Chennai')
    assert response.status_code == 503
    assert response.json()['detail'] == 'Catalogue unavailable; keep the data file with the project'
    assert client.get('/api/v1/india/hospitals?place_id=-1').status_code == 422
    assert client.get('/api/v1/india/hospitals?place_id=1&radius_km=999').status_code == 422


def test_public_api_and_navigation(client, citizen_client, monkeypatch):
    import backend.app.api.routes as routes
    monkeypatch.setattr(routes.india_discovery, 'search_places', lambda city, state: [{'id': 1, 'name': city, 'state': state}])
    response = client.get('/api/v1/india/places?city=Chennai&state=Tamil%20Nadu')
    assert response.status_code == 200
    assert response.json()['places'][0]['name'] == 'Chennai'
    for route in ['/', '/routine']:
        page = BeautifulSoup((citizen_client if route == '/' else client).get(route).text, 'html.parser')
        assert page.select('a[href="/map"]')


def test_device_coordinates_use_same_public_catalogue(catalogue, monkeypatch):
    monkeypatch.setattr(requests, 'request', lambda *a, **k: pytest.fail('Unexpected location upload'))
    before=catalogue.catalog_path.read_bytes()
    result=catalogue.hospitals_near_coordinates(13.0827,80.2707,5)
    assert [h['id'] for h in result['hospitals']]==['node/9','node/12']
    assert result['place']['name']=='your location'
    assert all(h['available_icu_beds'] is None for h in result['hospitals'])
    assert catalogue.catalog_path.read_bytes()==before


@pytest.mark.parametrize('lat,lon', [(float('nan'),80),(13,float('inf')),(0,0),(91,80),(13,181)])
def test_device_coordinates_reject_invalid_or_outside_india(catalogue,lat,lon):
    with pytest.raises(DiscoveryError): catalogue.hospitals_near_coordinates(lat,lon)


def test_nearby_api_is_private_in_body_and_read_only(client,monkeypatch,catalogue):
    from backend.app.api import routes
    monkeypatch.setattr(routes,'india_discovery',catalogue)
    response=client.post('/api/v1/india/nearby',json={'latitude':13.0827,'longitude':80.2707,'radius_km':5,'verified_only':False})
    assert response.status_code==200
    assert response.headers['Cache-Control']=='no-store'
    assert response.json()['hospitals'][0]['name']=='Near hospital'
    assert client.post('/api/v1/india/nearby',json={'latitude':100,'longitude':80}).status_code==422
    assert client.post('/api/v1/india/nearby',json={'latitude':13,'longitude':80,'radius_km':51}).status_code==422


def test_exact_duplicate_map_records_do_not_repeat_distances(catalogue):
    with sqlite3.connect(catalogue.catalog_path) as conn:
        conn.execute("INSERT INTO hospitals SELECT 'node/99',name,latitude,longitude,address,phone,website,source_url FROM hospitals WHERE id='node/9'")
    result = catalogue.hospitals_near(1)
    matches = [r for r in result['hospitals'] if r['name'] == 'Near hospital']
    assert len(matches) == 1
    assert result['total_matches'] == len(result['hospitals'])
