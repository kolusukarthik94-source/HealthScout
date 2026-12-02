import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_offline_pack_is_public_and_matches_reviewed_register(client):
 response=client.get('/static/data/offline-hospitals.json');assert response.status_code==200
 pack=response.json();original=json.loads((ROOT/'data/official_hospitals.json').read_text())
 assert len(pack['hospitals'])==len(original['hospitals'])==86
 assert pack['availability']=='unknown'
 assert pack['source_checked_at']==original['checked_at']
 allowed={'code','name','city','state','address','phone','latitude','longitude','source_url','source_name','source_checked_at','location_source_url','location_source_name','location_snapshot','location_note'}
 original_by_code={h['code']:h for h in original['hospitals']}
 for h in pack['hospitals']:
  assert set(h)<=allowed
  assert h['source_url']==original_by_code[h['code']]['source_url']
  assert h['name']==original_by_code[h['code']]['name']

def test_offline_entry_on_patient_and_staff_signin(client):
 for url in ['/login','/admin/login']:
  response=client.get(url);assert response.status_code==200
  # Explicit same-tab navigation bypasses the existing partial-page transition.
  assert 'href="/static/offline.html" target="_self"' in response.text
  assert 'offline-status.js'in response.text

def test_offline_resources_and_health_are_public(client):
 for url in ['/static/offline.html','/static/js/offline-page.js','/static/js/offline-directory.js','/static/js/offline-status.js','/static/css/offline.css','/static/fonts/Manrope-Variable.ttf']:
  assert client.get(url).status_code==200
 assert client.get('/health').json()=={'status':'ok'}
 assert client.get('/service-worker.js').headers['Service-Worker-Allowed']=='/'
