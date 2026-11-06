"""Build a public-only offline pack from the reviewed source register."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('code','name','city','state','address','phone','latitude','longitude','source_url','source_name','source_checked_at','location_source_url','location_source_name','location_snapshot','location_note')
def build():
    register = json.loads((ROOT/'data/official_hospitals.json').read_text())
    hospitals = [{key: row.get(key, '') for key in FIELDS} for row in register['hospitals']]
    assert all(row['code'].startswith('OFF-') and str(row['source_url']).startswith('https://') for row in hospitals)
    payload = {'schema_version':1,'source_checked_at':register['checked_at'],
               'coverage_note':register['coverage_note'], 'location_attribution':register['location_attribution'],
               'availability':'unknown','hospitals':hospitals}
    target = ROOT/'frontend/static/data/offline-hospitals.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n')
    print(f'Built offline pack: {len(hospitals)} public identities. No beds, doctors, fees or patient data.')
if __name__=='__main__':build()
