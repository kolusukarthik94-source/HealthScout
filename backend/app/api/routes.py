"""HTTP API with shared authorization and validated write paths."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from backend.app.models.database import db
from backend.config import config
from backend.app.models.entities import Hospital, Appointment, TriageResult
from backend.app.services.access import require_user, require_staff, require_superadmin, check_hospital_access, staff_appointments, require_beds, require_appointments
from backend.app.services.booking_service import create_booking
from backend.app.services.public_directory import public_hospitals, public_hospital, visible_hospital, nearby_reviewed
from backend.app.services.haversine import emergency_triage
from backend.app.services.analyzer import analytics_engine
from backend.app.services.scraper import scraper_service
from backend.app.services.export_service import export_service
from backend.utils.exceptions import ScrapingError
from backend.app.services.india_discovery import india_discovery, DiscoveryError

api_router = APIRouter(prefix='/api/v1', tags=['HealthScout API'])


@api_router.get('/india/places')
def search_indian_places(city: str = Query(..., min_length=2, max_length=100),
                         state: str = Query('all', max_length=100)):
    try:
        return {'places': india_discovery.search_places(city, state)}
    except DiscoveryError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@api_router.get('/india/hospitals')
def discover_indian_hospitals(place_id: int = Query(..., gt=0),
                              radius_km: int = Query(10, ge=2, le=50), verified_only: bool = True):
    try:
        return nearby_reviewed(india_discovery.hospitals_near(place_id, radius_km), verified_only)
    except DiscoveryError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc

class NearbyLocationRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    radius_km: int = Field(default=10, ge=2, le=50, strict=True)
    verified_only: bool = True


@api_router.post('/india/nearby')
def discover_near_device(payload: NearbyLocationRequest):
    # Body parameters keep precise coordinates out of URLs and browser history.
    # Reviewed registrations work even if the optional map catalogue is missing.
    # No location is saved.
    try:
        if payload.verified_only:
            if not (6 <= payload.latitude <= 38 and 68 <= payload.longitude <= 98):
                raise DiscoveryError('These coordinates are outside India. Search an Indian city instead.',422)
            return nearby_reviewed(dict(place=dict(name='your location',latitude=payload.latitude,longitude=payload.longitude),
                radius_km=payload.radius_km,hospitals=[],total_matches=0),True)
        return nearby_reviewed(india_discovery.hospitals_near_coordinates(
            payload.latitude, payload.longitude, payload.radius_km), payload.verified_only)
    except DiscoveryError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


class DrivingRouteRequest(BaseModel):
    latitude: float = Field(ge=6, le=38, allow_inf_nan=False)
    longitude: float = Field(ge=68, le=98, allow_inf_nan=False)
    destination_latitude: float = Field(ge=6, le=38, allow_inf_nan=False)
    destination_longitude: float = Field(ge=68, le=98, allow_inf_nan=False)


@api_router.post('/india/driving-route')
def calculate_driving_route(payload: DrivingRouteRequest, response: Response):
    from backend.app.services.road_routing import driving_route
    response.headers['Cache-Control'] = 'no-store'
    return driving_route(**payload.model_dump())


class BedUpdateRequest(BaseModel):
    available_icu_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    available_general_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    total_icu_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    total_general_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    cleaning_icu_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    cleaning_general_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    maintenance_icu_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    maintenance_general_beds: Optional[int] = Field(default=None, ge=0, strict=True)
    oxygen_available: Optional[bool] = None
    ventilator_available: Optional[bool] = None

class AppointmentCreateRequest(BaseModel):
    hospital_id: int = Field(gt=0)
    doctor_id: int = Field(gt=0)
    patient_name: str = Field(min_length=2, max_length=100)
    patient_phone: str = Field(min_length=10, max_length=24)
    patient_email: Optional[str] = Field(default=None, max_length=254)
    appointment_date: str
    time_slot: str
    reason: str = Field(min_length=1, max_length=500)

@api_router.get('/emergency', response_model=List[TriageResult])
def get_emergency_triage(lat:Optional[float]=Query(None,ge=-90,le=90,allow_inf_nan=False),
                         lon:Optional[float]=Query(None,ge=-180,le=180,allow_inf_nan=False),
                         district:Optional[str]=None, limit:int=Query(3,ge=1,le=10),
                         oxygen_only:bool=False, ventilator_only:bool=False):
    if (lat is None) != (lon is None):
        raise HTTPException(422, "Provide both latitude and longitude.")
    district = district.strip() if district else None
    if lat is None and not district:
        raise HTTPException(422, "Choose a district or provide your latitude and longitude before calculating distances.")
    return emergency_triage(lat,lon,district,limit,oxygen_only,ventilator_only)

@api_router.get('/hospitals',response_model=List[Hospital])
def list_hospitals(district:Optional[str]=None,specialty:Optional[str]=None,
                   only_icu:bool=False,q:Optional[str]=Query(None,max_length=100)):
    return public_hospitals(district=district,specialty=specialty,
        only_icu_available=only_icu,search_query=q)

@api_router.get('/hospitals/{hospital_id}',response_model=Hospital)
def get_hospital(hospital_id:int):
    hospital=db.get_hospital_by_id(hospital_id)
    if not hospital or not visible_hospital(hospital):
        raise HTTPException(404,'Hospital is not in the reviewed patient directory')
    return public_hospital(hospital)

@api_router.post('/hospitals/{hospital_id}/beds')
def update_hospital_beds(hospital_id:int,payload:BedUpdateRequest,user=Depends(require_beds)):
    check_hospital_access(user,hospital_id)
    if all(value is None for value in payload.model_dump().values()):
        raise HTTPException(422,'Provide at least one census value')
    try:
        success=db.update_bed_counts(hospital_id,payload.available_icu_beds,
            payload.available_general_beds,payload.total_icu_beds,payload.total_general_beds,
            oxygen_available=payload.oxygen_available,ventilator_available=payload.ventilator_available,
            actor_user_id=user['user_id'],**{k:v for k,v in payload.model_dump().items() if k.startswith(('cleaning_', 'maintenance_'))})
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    if not success:
        raise HTTPException(404,'Hospital bed record not found')
    return {'message':'Bed counts updated','hospital_id':hospital_id}

@api_router.get('/analytics/kpis')
def get_analytics_kpis():
    return analytics_engine.get_summary_kpis()

@api_router.get('/analytics/districts')
def get_district_analytics():
    return analytics_engine.get_district_aggregation()

@api_router.get('/analytics/specialties')
def get_specialty_analytics():
    return analytics_engine.get_specialty_breakdown()

@api_router.post('/scrape/trigger')
def trigger_scraping(user=Depends(require_superadmin)):
    try:
        results=scraper_service.run_concurrent_scraping()
    except ScrapingError as exc:
        raise HTTPException(409,str(exc)) from exc
    return {'status':'completed','total_targets':len(results),'results':results}

@api_router.get('/scrape/logs')
def get_scrape_logs(limit:int=Query(20,ge=1,le=100),user=Depends(require_superadmin)):
    return db.get_recent_scrape_logs(limit=limit)

@api_router.post('/appointments',response_model=Appointment)
def book_appointment(payload:AppointmentCreateRequest,user=Depends(require_user)):
    try:
        return create_booking(user_id=user['user_id'],**payload.model_dump())
    except LookupError as exc:
        raise HTTPException(404,str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc

@api_router.get('/export/appointments/csv')
def download_appointments_csv(user=Depends(require_appointments)):
    return Response(export_service.generate_appointments_csv(staff_appointments(user)),media_type='text/csv',
        headers={'Content-Disposition':'attachment; filename=healthscout_appointments.csv'})

@api_router.get('/export/csv')
def download_csv():
    return Response(export_service.generate_csv_report(),media_type='text/csv',
        headers={'Content-Disposition':'attachment; filename=healthscout_census.csv'})

@api_router.get('/export/excel')
def download_excel():
    return Response(export_service.generate_excel_workbook().getvalue(),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition':'attachment; filename=healthscout_report.xlsx'})

@api_router.get('/export/pdf')
def download_pdf():
    return Response(export_service.generate_pdf_report().getvalue(),media_type='application/pdf',
        headers={'Content-Disposition':'attachment; filename=healthscout_report.pdf'})
