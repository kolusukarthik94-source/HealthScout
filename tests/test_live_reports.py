import io
import json
import re
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup
import pytest
from PIL import Image
from backend.app.models.database import db
from backend.app.services.live_reports import snapshot
from backend.config import config


def test_page_loads_data_not_prebuilt_images_or_forecast(client,monkeypatch):
    from backend.app.services.visualizer import visualizer_engine
    monkeypatch.setattr(visualizer_engine,'get_all_dashboard_charts',lambda:pytest.fail('Static charts should not render on page load'))
    html=client.get('/analytics').text;soup=BeautifulSoup(html,'html.parser')
    assert soup.select_one('#reportFilters') and soup.select_one('script[src^="/static/js/reports.js"]')
    assert not soup.select('img[src^="data:image"]')
    assert '2.2 percentage' not in html and 'CRITICAL PEAK SURGE' not in html


def test_snapshot_changes_with_database_and_unchanged_revision_stays_stable(client):
    before=client.get('/api/v1/reports/snapshot?hospital_id=1&include_demo=true').json()
    assert before['totals']['current']==1
    assert snapshot(hospital_id=1,include_demo=True)['revision']==before['revision']
    db.update_bed_counts(1,3,8,cleaning_icu_beds=2,maintenance_icu_beds=1)
    after=client.get('/api/v1/reports/snapshot?hospital_id=1&include_demo=true').json()
    assert after['totals']['available']==3 and after['revision']!=before['revision']
    assert sum(after['totals'][k] for k in ('available','occupied','cleaning','maintenance'))==after['totals']['total']
    assert after['totals']['occupancy_pct']==round(after['totals']['occupied']/after['totals']['total']*100,1)


def test_expired_data_is_unknown_and_zero_is_a_real_observation():
    db.update_bed_counts(1,0,0)
    assert snapshot(hospital_id=1,include_demo=True)['totals']['available']==0
    with db.get_connection() as conn:conn.execute("UPDATE bed_status SET last_updated='2000-01-01' WHERE hospital_id=1")
    report=snapshot(hospital_id=1,include_demo=True)
    assert report['totals']['available'] is None and report['totals']['current']==0
    assert report['hospitals'][0]['available'] is None
    assert report['districts'][0]['available'] is None and report['valid_until'] is None


def test_district_hospital_and_ward_filters_do_not_leak_other_regions(client):
    h=db.get_hospital_by_id(1)
    data=client.get('/api/v1/reports/snapshot',params={'district':h.district,'hospital_id':1,'ward':'general','include_demo':'true'}).json()
    assert len(data['hospitals'])==1 and data['hospitals'][0]['id']==1
    assert data['totals']['available']==h.bed_status.available_general_beds
    assert all(x['district']==h.district for x in data['choices']['hospitals'])
    assert data['fees']
    for params in [{'district':'Guntur','hospital_id':1},{'district':'not listed'},{'hospital_id':99999},{'ward':'bad'}]:
        assert client.get('/api/v1/reports/snapshot',params=params).status_code==422


def test_real_history_requires_saved_updates_and_never_exposes_audit_identity():
    assert snapshot(hospital_id=1,include_demo=True)['history']==[]
    actor=db.get_user_by_username('admin')
    db.update_bed_counts(1,4,7,actor_user_id=actor.id)
    db.update_bed_counts(1,2,7,actor_user_id=actor.id)
    data=snapshot(hospital_id=1,include_demo=True)
    assert [p['available'] for p in data['history']]==[4,2]
    assert snapshot()['history']==[]
    encoded=json.dumps(data)
    for private in ('actor_user_id','before_census','patient_name','patient_phone','password_hash','sessions'):
        assert private not in encoded


def test_non_demo_reports_do_not_promote_sample_beds(monkeypatch):
    from dataclasses import replace
    from backend.app.services import live_reports
    monkeypatch.setattr(live_reports,'config',replace(config,DEMO_MODE=False))
    data=snapshot(hospital_id=1,include_demo=True)
    assert data['totals']['current']==0 and data['totals']['available'] is None


def test_empty_database_and_missing_report_do_not_invent_values(client):
    with db.get_connection() as conn:
        conn.execute('DELETE FROM bed_status');conn.execute('DELETE FROM doctors')
    data=snapshot(hospital_id=1)
    assert data['fees']==[] and data['totals']['unconfirmed']==1
    assert data['totals']['available'] is None
    with db.get_connection() as conn:conn.execute('DELETE FROM hospitals')
    data=snapshot();assert data['totals']['hospitals']==0 and data['districts']==[]
    assert client.get('/analytics').status_code==200


def test_download_is_generated_from_selection_and_unavailable_without_data(client):
    response=client.get('/api/v1/reports/chart.png?kind=beds&hospital_id=1&include_demo=true')
    assert response.status_code==200 and response.headers['content-type']=='image/png'
    image=Image.open(io.BytesIO(response.content));assert image.width>100 and image.height>100
    assert response.headers['cache-control']=='no-store'
    with db.get_connection() as conn:conn.execute("UPDATE bed_status SET last_updated='2000-01-01'")
    assert client.get('/api/v1/reports/chart.png?kind=beds&hospital_id=1&include_demo=true').status_code==409


def test_public_home_summary_refresh_does_not_need_patient_session(client):
    assert client.get('/',follow_redirects=False).status_code==303
    response=client.get('/availability/home');soup=BeautifulSoup(response.text,'html.parser')
    assert response.status_code==200 and response.headers['cache-control']=='no-store'
    assert soup.select_one('[data-availability-region=summary]')
    assert not soup.select('form,script,nav')


def test_no_selection_returns_choices_without_counts_or_charts(client):
    data=client.get('/api/v1/reports/snapshot').json()
    assert data['selection_required'] and len(data['choices']['hospitals'])==10
    for key in ('hospitals','history','fees','districts'):assert data[key]==[]
    assert data['totals']['available'] is None
    assert client.get('/api/v1/reports/chart.png?include_demo=true').status_code==422
    page=BeautifulSoup(client.get('/analytics').text,'html.parser')
    assert page.select_one('#reportContent').has_attr('hidden')
    assert not page.select_one('#reportDemo').has_attr('checked')


def test_sample_numbers_are_opt_in_and_sources_are_explicit(client):
    data=client.get('/api/v1/reports/snapshot?hospital_id=1').json()
    assert data['provenance']['bed_source']=='demo' and data['provenance']['sample_hidden']
    assert data['totals']['available'] is None and data['fees']==[] and data['history']==[]
    data=client.get('/api/v1/reports/snapshot?hospital_id=1&include_demo=true').json()
    assert data['totals']['available']==12 and data['fees']
    assert not data['provenance']['sample_hidden']
    default=BeautifulSoup(client.get('/hospitals/1').text,'html.parser').select_one('[data-availability-region=beds]')
    bed_text_no_time = re.sub(r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}', '', default.text)
    assert 'sample records only' in default.text and '12' not in bed_text_no_time and '45 total beds' not in default.text
    sample=BeautifulSoup(client.get('/hospitals/1?show_sample=true').text,'html.parser').select_one('[data-availability-region=beds]')
    assert 'SAMPLE DATA' in sample.text and '12' in sample.text


def test_hospital_staff_report_is_shown_without_demo_opt_in():
    with db.get_connection() as conn:conn.execute("UPDATE bed_status SET data_source='staff' WHERE hospital_id=1")
    data=snapshot(hospital_id=1)
    assert data['totals']['available']==12 and data['provenance']['bed_source']=='staff'
    assert snapshot()['totals']['available'] is None
