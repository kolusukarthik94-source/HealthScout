"""Separate approved hospital identities from classroom data and map-only listings.
Identity approval is never presented as accreditation or a clinical quality score.
"""
from datetime import datetime, timezone
from backend.config import config
from backend.app.models.database import db
from backend.app.services.india_discovery import distance_km


def identity_reviewed(hospital):
    return bool(hospital and hospital.is_verified and
                (not hospital.bed_status or hospital.bed_status.data_source != 'demo'))


def visible_hospital(hospital):
    return bool(hospital and (config.SHOW_DEMO_DIRECTORY or identity_reviewed(hospital)))


def public_hospital(hospital):
    """No placeholders, stale counts or scraped claims for official-source imports."""
    updates={}
    if not config.SHOW_DEMO_DIRECTORY:updates["rating"]=None
    if hospital.directory_source and (not hospital.bed_status or not hospital.bed_status.is_usable or hospital.bed_status.data_source!="staff"):
        updates["bed_status"]=None
    return hospital.model_copy(update=updates)


def public_hospitals(**filters):
    # No evidence-backed rating provider exists in this project.
    if 'sort_by' in filters and filters['sort_by'] not in ('beds','name'):
        filters['sort_by']='name'
    hospitals=[h for h in db.get_all_hospitals(**filters) if visible_hospital(h)]
    hospitals=[public_hospital(h) for h in hospitals]
    if filters.get('only_icu_available'):hospitals=[h for h in hospitals if h.bed_status and h.bed_status.is_usable and h.bed_status.available_icu_beds>0]
    if filters.get('sort_by')=='beds':
        hospitals.sort(key=lambda h:(-(h.bed_status.available_icu_beds if h.bed_status and h.bed_status.is_usable else -1),h.name.casefold()))
    else:
        hospitals.sort(key=lambda h:h.name.casefold())
    return hospitals


def nearby_reviewed(payload, verified_only=True):
    """Rank reviewed identities first, then distance; keep other sources opt-in."""
    origin=payload['place']; radius=payload['radius_km']
    registered=[]
    for hospital in db.get_all_hospitals():
        if not identity_reviewed(hospital):
            continue
        distance=distance_km(origin['latitude'],origin['longitude'],hospital.latitude,hospital.longitude)
        if distance>radius:
            continue
        hospital=public_hospital(hospital)
        provenance=hospital.directory_source
        bed=hospital.bed_status
        fresh=bool(bed and bed.is_usable)
        specialties=sorted({d.specialty for d in hospital.doctors})
        service_count=len(specialties)+(int(bed.oxygen_available)+int(bed.ventilator_available) if fresh else 0)
        registered.append(dict(id=f'healthscout/{hospital.id}',name=hospital.name,
            latitude=hospital.latitude,longitude=hospital.longitude,distance_km=round(distance,2),
            address=hospital.address,phone=hospital.phone,website=hospital.website,
            identity_reviewed=True,source=provenance['source_name'] if provenance else 'HealthScout · identity reviewed',
            directory_source=provenance,source_url=provenance['source_url'] if provenance else f'/hospitals/{hospital.id}',detail_url=f'/hospitals/{hospital.id}',
            specialties=specialties,service_count=service_count,
            service_report_current=fresh,clinical_quality_verified=False,
            available_icu_beds=None,available_general_beds=None,booking_available=bool(hospital.doctors)))
    mapped_ids={h['directory_source']['location_source_url'].removeprefix('https://www.openstreetmap.org/') for h in registered if h['directory_source']}
    public=[] if verified_only else [dict(h,identity_reviewed=False,clinical_quality_verified=False)
        for h in payload['hospitals'] if str(h.get('name','')).strip() and h['id'] not in mapped_ids]
    rows=registered+public
    rows.sort(key=lambda h:(not h['identity_reviewed'],h['distance_km'],-h.get('service_count',0),h['name'].casefold()))
    return dict(payload,hospitals=rows[:200],total_matches=len(registered)+(0 if verified_only else max(0,payload['total_matches']-sum(h['id'] in mapped_ids for h in payload['hospitals']))),
        truncated=len(rows)>200 or (not verified_only and payload.get('truncated',False)),
        verified_only=verified_only,reviewed_matches=len(registered),
        ranking='Identity review, distance, then listed specialties and currently reported equipment. No clinical quality ranking.',
        source_note='Official hospital/government sources and reviewed HealthScout registrations'+(' and optional public map listings' if not verified_only else ''),
        checked_at=datetime.now(timezone.utc).isoformat())
