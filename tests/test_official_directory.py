"""Official identity data must never create bed availability, staff access or slots."""
import csv
import io
import json
import pytest
from bs4 import BeautifulSoup
from backend.config import config
from backend.app.models.database import db
from backend.app.services.official_directory import entries,import_hospitals

@pytest.fixture
def populated():
    old=config.SHOW_DEMO_DIRECTORY
    object.__setattr__(config,'SHOW_DEMO_DIRECTORY',False)
    ids=import_hospitals(db)
    try:yield ids
    finally:object.__setattr__(config,'SHOW_DEMO_DIRECTORY',old)


def private_rows():
    with db.get_connection() as conn:
        return {t:[tuple(r) for r in conn.execute(f'SELECT * FROM {t} ORDER BY id')] for t in ('users','appointments','doctors','hospital_applications')}


def test_repeatable_import_preserves_every_existing_record():
    before=private_rows()
    with db.get_connection() as conn:
        old={t:[tuple(r) for r in conn.execute(f'SELECT * FROM {t} ORDER BY id')] for t in ('hospitals','bed_status')}
    added=import_hospitals(db)
    assert len(added)==len(entries()) and import_hospitals(db)==[]
    assert private_rows()==before
    with db.get_connection() as conn:
        for t,rows in old.items():
            assert [tuple(r) for r in conn.execute(f'SELECT * FROM {t} ORDER BY id LIMIT ?', (len(rows),))]==rows
        assert conn.execute("SELECT COUNT(*) FROM bed_status WHERE hospital_id IN (%s) AND data_source='unknown' AND last_updated='unknown'" % ','.join('?'*len(added)),added).fetchone()[0]==len(entries())


def test_visible_sources_and_unknown_census_everywhere(client,populated):
    hospitals=client.get('/api/v1/hospitals').json()
    assert len(hospitals)==len(entries())
    for h in hospitals:
        assert h['directory_source']['source_url'].startswith('https://')
        assert h['directory_source']['source_checked_at'] in {'2026-10-27','2026-10-29','2026-11-03'}
        assert h['bed_status'] is None and h['rating'] is None and h['doctors']==[]
    first=hospitals[0]
    detail=client.get(f"/hospitals/{first['id']}")
    assert detail.status_code==200
    page=BeautifulSoup(detail.text,'html.parser')
    assert page.select_one('.hospital-source a')['href']==first['directory_source']['source_url']
    assert [n.text for n in page.select('.bed-metric-value strong')]==['Unknown','Unknown']
    assert 'HealthScout booking is not enabled' in page.text
    assert not page.select('a[href="tel:"]')
    assert 'Official source' in client.get('/routine?q=Chennai').text
    assert client.get('/api/v1/hospitals?only_icu=true').json()==[]
    kpis=client.get('/api/v1/analytics/kpis').json()
    assert kpis['available_icu_beds'] is None and kpis['total_icu_beds'] is None
    assert kpis['hospitals_with_usable_census']==0
    assert all(r['available_icu'] is None for r in client.get('/api/v1/analytics/districts').json())
    from backend.app.services.visualizer import visualizer_engine
    assert visualizer_engine.generate_bed_census_pie()==''
    csv_rows=list(csv.DictReader(io.StringIO(client.get('/api/v1/export/csv').text)))
    assert len(csv_rows)==len(entries())
    assert all(r['Available ICU Beds']=='' and r['Oxygen Available']=='Unknown' for r in csv_rows)
    from backend.app.services.live_reports import snapshot
    assert snapshot(hospital_id=first['id'])['totals']['available'] is None


def test_gps_returns_sourced_chennai_results_without_fake_beds(client,populated):
    payload=dict(latitude=13.0827,longitude=80.2707,radius_km=10)
    response=client.post('/api/v1/india/nearby',json=payload)
    assert response.status_code==200
    rows=response.json()['hospitals']
    assert len(rows)>=5
    assert all(h['identity_reviewed'] and h['directory_source'] for h in rows)
    assert all(h['available_icu_beds'] is None and h['booking_available'] is False for h in rows)
    assert [h['distance_km'] for h in rows]==sorted(h['distance_km'] for h in rows)


def test_authorised_staff_report_is_the_only_availability_path(client,admin_client,populated):
    hospital_id=populated[0]
    payload=dict(available_icu_beds=2,total_icu_beds=10,available_general_beds=7,total_general_beds=30,oxygen_available=True,ventilator_available=False)
    assert client.post(f'/api/v1/hospitals/{hospital_id}/beds',json=payload).status_code==401
    with pytest.raises(ValueError,match='authorised staff'):
        db.update_bed_counts(hospital_id,2,7,10,30,data_source='scrape')
    assert admin_client.post(f'/api/v1/hospitals/{hospital_id}/beds',json=payload).status_code==200
    h=client.get(f'/api/v1/hospitals/{hospital_id}').json()
    assert h['bed_status']['available_icu_beds']==2 and h['bed_status']['data_source']=='staff'
    assert import_hospitals(db)==[]
    assert client.get(f'/api/v1/hospitals/{hospital_id}').json()['bed_status']['available_icu_beds']==2
    from backend.app.services.live_reports import snapshot
    assert snapshot(hospital_id=hospital_id)['totals']['available']==2
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET last_updated='2000-01-01T00:00:00+00:00' WHERE hospital_id=?",(hospital_id,))
    assert client.get(f'/api/v1/hospitals/{hospital_id}').json()['bed_status'] is None
    assert snapshot(hospital_id=hospital_id)['totals']['available'] is None


def test_catalogue_has_identity_sources_but_no_invented_operational_data():
    for row in entries():
        assert not {'doctors','rating','available_beds','available_icu_beds','staff','slots'}.intersection(row)
        assert row['location_source_url'].startswith('https://www.openstreetmap.org/') or (row['code']=='OFF-AP-AIIMS-MG' and row['location_source_url'].startswith('https://environmentclearance.nic.in/'))
        assert row['source_url']!=row['location_source_url']


def test_all_states_and_territories_have_searchable_sourced_hospitals(client,populated):
    from backend.app.services.india_discovery import STATES, UNION_TERRITORIES
    by_state={row['state']:row for row in entries()}
    assert set(by_state)==set(STATES+UNION_TERRITORIES)
    for state,row in by_state.items():
        response=client.post('/api/v1/india/nearby',json=dict(
            latitude=row['latitude'],longitude=row['longitude'],radius_km=2))
        assert response.status_code==200,state
        matches=[h for h in response.json()['hospitals'] if h['name']==row['name']]
        assert len(matches)==1,state
        assert matches[0]['directory_source']['source_url']==row['source_url']
        assert matches[0]['available_icu_beds'] is None
    page=BeautifulSoup(client.get('/map').text,'html.parser')
    coverage=page.select_one('#official-coverage').text
    assert f'{len(entries())} hospitals from official sources' in coverage
    assert '28 states' in coverage and '8 union territories' in coverage


def test_expansion_preserves_earlier_official_listings_and_staff_reports(monkeypatch,admin_client):
    from backend.app.services import official_directory
    all_entries=entries()
    with monkeypatch.context() as partial:
        partial.setattr(official_directory,'entries',lambda:all_entries[:15])
        old_ids=official_directory.import_hospitals(db)
        assert len(old_ids)==15
        assert admin_client.post(f'/api/v1/hospitals/{old_ids[0]}/beds',json=dict(
            available_icu_beds=2,total_icu_beds=10,available_general_beds=7,
            total_general_beds=30,oxygen_available=True,ventilator_available=False)).status_code==200
    with db.get_connection() as conn:
        old_bed=tuple(conn.execute('SELECT * FROM bed_status WHERE hospital_id=?',(old_ids[0],)).fetchone())
        old_hospital=tuple(conn.execute('SELECT * FROM hospitals WHERE id=?',(old_ids[0],)).fetchone())
    before=private_rows()
    new_ids=official_directory.import_hospitals(db)
    assert len(new_ids)==len(all_entries)-15
    assert private_rows()==before
    with db.get_connection() as conn:
        assert tuple(conn.execute('SELECT * FROM bed_status WHERE hospital_id=?',(old_ids[0],)).fetchone())==old_bed
        assert tuple(conn.execute('SELECT * FROM hospitals WHERE id=?',(old_ids[0],)).fetchone())==old_hospital
        for hospital_id in new_ids:
            row=conn.execute('SELECT data_source,last_updated FROM bed_status WHERE hospital_id=?',(hospital_id,)).fetchone()
            assert tuple(row)==('unknown','unknown')


@pytest.mark.parametrize('error',['state','identity','location','date'])
def test_catalogue_rejects_unreviewed_duplicate_or_invalid_metadata(tmp_path,monkeypatch,error):
    from backend.app.services import official_directory
    records=json.loads(json.dumps(entries()[:2]))
    if error=='state':records[0]['state']='Imaginary state'
    if error=='identity':
        for key in ('name','city','state'):records[1][key]=records[0][key]
    if error=='location':records[1]['location_source_url']=records[0]['location_source_url']
    if error=='date':records[0]['source_checked_at']='not checked'
    target=tmp_path/'invalid.json';target.write_text(json.dumps({'hospitals':records}))
    monkeypatch.setattr(official_directory,'CATALOGUE',target)
    entries.cache_clear()
    try:
        with pytest.raises(ValueError):entries()
    finally:entries.cache_clear()


def test_aiims_mangalagiri_in_40km_reviewed_search(client,populated):
    # Synthetic origin at Vijayawada city centre, not the user's private GPS.
    response=client.post('/api/v1/india/nearby',json={'latitude':16.5062,'longitude':80.6480,'radius_km':40,'verified_only':True})
    assert response.status_code==200
    row=next(h for h in response.json()['hospitals'] if 'AIIMS' in h['name'] and 'Mangalagiri' in h['name'])
    assert 0<row['distance_km']<40 and row['identity_reviewed']
    assert row['available_icu_beds'] is None and row['available_general_beds'] is None
    assert not row['booking_available']
    assert row['directory_source']['source_url']=='https://www.aiimsmangalagiri.edu.in/'


def test_every_reviewed_hospital_at_all_supported_radii(client,populated):
    from math import radians,sin,cos,atan2,sqrt
    rows=entries()
    def distance(a,b):
        p,q=radians(a['latitude']),radians(b['latitude'])
        v=sin((q-p)/2)**2+cos(p)*cos(q)*sin(radians(b['longitude']-a['longitude'])/2)**2
        return 6371*2*atan2(sqrt(v),sqrt(max(0,1-v)))
    for origin in rows:
        for radius in (2,5,10,15,20,25,30,35,40,45,50):
            response=client.post('/api/v1/india/nearby',json=dict(latitude=origin['latitude'],longitude=origin['longitude'],radius_km=radius,verified_only=True))
            assert response.status_code==200,(origin['code'],radius)
            actual={h['name'] for h in response.json()['hospitals']}
            expected={h['name'] for h in rows if distance(origin,h)<=radius}
            assert actual==expected,(origin['code'],radius,actual^expected)
