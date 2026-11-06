"""Curated public facts. Importing a listing never grants staff access or reports beds."""
import json
import math
import re
from copy import deepcopy
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from backend.app.services.india_discovery import STATES, UNION_TERRITORIES

CATALOGUE = Path(__file__).resolve().parents[3] / 'data/official_hospitals.json'


def _url(value):
    parsed=urlsplit(value)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Official directory links must be public HTTPS URLs.')


@lru_cache(maxsize=1)
def entries():
    data=json.loads(CATALOGUE.read_text(encoding='utf-8'))
    records=data['hospitals']; seen=set(); identities=set(); locations=set()
    for row in records:
        code=row['code']
        if not re.fullmatch(r'OFF-[A-Z0-9-]{3,28}',code) or code in seen:
            raise ValueError('Invalid or duplicate official hospital code.')
        seen.add(code)
        for field in ('name','city','state','address','source_name','location_note'):
            if not isinstance(row[field],str) or not row[field].strip():raise ValueError('Missing hospital identity field.')
        if row['state'] not in STATES + UNION_TERRITORIES:
            raise ValueError('Use a recognised Indian state or union territory.')
        identity=tuple(row[k].strip().casefold() for k in ('name','city','state'))
        if identity in identities or row['location_source_url'] in locations:
            raise ValueError('Duplicate hospital identity or map location; review the branch before importing.')
        identities.add(identity); locations.add(row['location_source_url'])
        for field in ('source_checked_at','location_snapshot'):
            date.fromisoformat(row[field])
        for field in ('source_url','location_source_url'):_url(row[field])
        for source in row.get('additional_sources',[]):_url(source['url'])
        for field in ('phone','emergency_phone'):
            if row[field] and not re.fullmatch(r'\+?\d{10,13}',row[field]):raise ValueError('Invalid public contact number.')
        lat,lon=row['latitude'],row['longitude']
        if not (math.isfinite(lat) and math.isfinite(lon) and 6<=lat<=38 and 68<=lon<=98):raise ValueError('Invalid hospital map location.')
    return tuple(records)


def source_for(code):
    row=next((r for r in entries() if r['code']==code),None)
    if row is None:return None
    keys=('source_name','source_url','source_checked_at','additional_sources','location_source_name','location_source_url','location_snapshot','location_note')
    return deepcopy({k:row[k] for k in keys})


def import_hospitals(database):
    """Atomic, repeatable insert. Never overwrite accounts, censuses, schedules or edits."""
    added=[]
    with database.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        for row in entries():
            if conn.execute('SELECT 1 FROM hospitals WHERE code=?',(row['code'],)).fetchone():continue
            # Never attach directory facts to an existing hospital's unrelated record.
            if conn.execute('SELECT 1 FROM hospitals WHERE lower(name)=lower(?) AND lower(district)=lower(?)',
                            (row['name'],row['city'])).fetchone():
                raise ValueError(f"Hospital already exists under a different code: {row['code']}. Review before importing.")
            hospital_id=conn.execute('''INSERT INTO hospitals
                (name,code,address,district,state,latitude,longitude,phone,emergency_phone,email,rating,website,is_verified)
                VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL,?,1)''',
                tuple(row[k] for k in ('name','code','address','city','state','latitude','longitude','phone','emergency_phone'))+(row['source_url'],)).lastrowid
            # Zero is an internal unreported placeholder, never a public availability count.
            conn.execute('''INSERT INTO bed_status(hospital_id,total_icu_beds,available_icu_beds,
                total_general_beds,available_general_beds,oxygen_available,ventilator_available,last_updated,data_source)
                VALUES (?,0,0,0,0,0,0,'unknown','unknown')''',(hospital_id,))
            added.append(hospital_id)
    return added
