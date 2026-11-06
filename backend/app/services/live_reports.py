"""Read one SQL snapshot; expose only aggregate bed reports and public doctor fees."""
import hashlib
import json
import math
from datetime import datetime, timezone
import pandas as pd
from backend.config import config
from backend.app.models.database import db
from backend.app.models.entities import BedStatus


def epoch(value):
    try:
        date = datetime.fromisoformat(value)
        return date.replace(tzinfo=timezone.utc).timestamp() if date.tzinfo is None else date.timestamp()
    except (ValueError, TypeError):
        return None


def snapshot(district='all', hospital_id=None, ward='icu', include_demo=False):
    if ward not in ('icu', 'general'):
        raise ValueError('Choose ICU or general beds.')
    now = datetime.now(timezone.utc).timestamp()
    include_demo = bool(include_demo and config.DEMO_MODE and config.SHOW_DEMO_DIRECTORY)
    allowed = {'staff', 'scrape'} | ({'demo'} if include_demo else set())
    with db.get_connection() as conn:
        conn.execute('BEGIN')
        hospitals = [dict(r) for r in conn.execute('SELECT id,name,code,district,is_verified FROM hospitals ORDER BY name')]
        censuses = {r['hospital_id']:dict(r) for r in conn.execute('SELECT * FROM bed_status')}
        doctors = [dict(r) for r in conn.execute('SELECT hospital_id,specialty,consultation_fee FROM doctors WHERE is_active=1')]
        audits = [dict(r) for r in conn.execute('SELECT after_census,recorded_at FROM bed_update_audit WHERE hospital_id=? AND recorded_at>=? ORDER BY id DESC LIMIT 100',
            (hospital_id,datetime.fromtimestamp(now-7*86400,timezone.utc).strftime('%Y-%m-%d %H:%M:%S')))] if hospital_id else []
    if not config.SHOW_DEMO_DIRECTORY:
        hospitals = [h for h in hospitals if h['is_verified'] and censuses.get(h['id'],{}).get('data_source')!='demo']
    districts = sorted({h['district'] for h in hospitals})
    if district != 'all' and district not in districts:
        raise ValueError('Choose a listed district.')
    choices = [h for h in hospitals if district == 'all' or h['district'] == district]
    if hospital_id is not None and not any(h['id']==hospital_id for h in choices):
        raise ValueError('Choose a hospital within the selected district.')
    selected = [h for h in choices if h['id']==hospital_id] if hospital_id else []
    ids = {h['id'] for h in selected}
    rows=[];expiry=[];observations=[]
    for h in selected:
        entry=dict(h,current=False,source='unknown',available=None,occupied=None,cleaning=None,maintenance=None,total=None)
        raw=censuses.get(h['id'])
        from backend.app.services.official_directory import source_for
        if source_for(h['code']) and raw and raw['data_source']!='staff':raw=None
        if raw:
            entry['source'] = raw['data_source']
            entry['reported_at'] = epoch(raw['last_updated'])
            try:
                bed=BedStatus(**raw)
                reported=epoch(bed.last_updated)
                until=reported+config.BED_MAX_AGE_MINUTES*60 if reported is not None else None
                if bed.data_source in allowed and reported is not None and reported <= now < until:
                    counts={key:getattr(bed,f'{key}_{ward}_beds') for key in ('available','cleaning','maintenance','total')}
                    counts['occupied']=counts['total']-sum(counts[k] for k in ('available','cleaning','maintenance'))
                    entry.update(**counts,current=True,source=bed.data_source)
                    expiry.append(until);observations.append(reported)
            except ValueError:
                pass
        rows.append(entry)
    current=[r for r in rows if r['current']]
    totals={key:sum(r[key] for r in current) if current else None for key in ('available','occupied','cleaning','maintenance','total')}
    totals.update(hospitals=len(rows),current=len(current),unconfirmed=len(rows)-len(current),
                  occupancy_pct=round(totals['occupied']/totals['total']*100,1) if totals['total'] else None)
    # Unknown never becomes zero. Only the selected hospital contributes data.
    regional=[]
    for name in sorted({r['district'] for r in rows}):
        local=[r for r in rows if r['district']==name];fresh=[r for r in local if r['current']]
        regional.append(dict(district=name,hospitals=len(local),current=len(fresh),
            **{k:sum(r[k] for r in fresh) if fresh else None for k in ('available','occupied','total')}))
    fees=[]
    records=[d for d in doctors if (include_demo or censuses.get(d['hospital_id'],{}).get('data_source')!='demo') and d['hospital_id'] in ids and d['consultation_fee'] is not None and math.isfinite(d['consultation_fee']) and d['consultation_fee']>=0]
    if records:
        frame=pd.DataFrame(records)
        grouped=frame.groupby('specialty').agg(average=('consultation_fee','mean'),doctors=('consultation_fee','count')).reset_index()
        grouped['average']=grouped['average'].round(2)
        fees=grouped.sort_values('average',ascending=False).to_dict('records')
    history=[]
    for audit in reversed(audits):
        try:
            raw=json.loads(audit['after_census']);bed=BedStatus(**raw)
            recorded=epoch(audit['recorded_at']);observed=epoch(bed.last_updated)
            if recorded is None or observed is None or not now-7*86400 <= recorded <= now or bed.data_source not in allowed or not (-1 <= recorded-observed <= config.BED_MAX_AGE_MINUTES*60):continue
            history.append(dict(at=recorded,available=getattr(bed,f'available_{ward}_beds'),total=getattr(bed,f'total_{ward}_beds')))
        except (ValueError,TypeError):
            continue
    data=dict(filters=dict(district=district,hospital_id=hospital_id,ward=ward,include_demo=include_demo),choices=dict(districts=districts,hospitals=choices),
        selection_required=hospital_id is None,provenance=dict(
            bed_source=rows[0]['source'] if rows else None,
            reported_at=rows[0].get('reported_at') if rows else None,
            sample_hidden=bool(rows and rows[0]['source']=='demo' and not include_demo),
            fees_source='Project sample records' if rows and rows[0]['source']=='demo' else 'Hospital directory records'),
        totals=totals,hospitals=rows,districts=regional,fees=fees,history=history,
        last_reported_at=max(observations,default=None),valid_until=min(expiry,default=None),demo_mode=config.DEMO_MODE)
    data['revision']=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:20]
    data['generated_at']=now
    return data
