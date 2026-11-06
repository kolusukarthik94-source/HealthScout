"""HealthScout demo application with scoped patient and hospital access."""
import json
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Request, Form, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, Response, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from backend.config import config
from backend.utils.logger import logger
from backend.utils.exceptions import AuthenticationError, DatabaseError, ScrapingError, GeolocationError
from backend.app.models.database import db
from backend.app.api.routes import api_router
from backend.app.services.access import (current_user, require_user, require_staff, require_superadmin,
    check_hospital_access, accessible_appointment, staff_appointments, require_beds, require_appointments, can, STAFF_ROLES)
from backend.app.services.booking_service import create_booking, TIME_SLOTS, local_now
from backend.app.services.schedules import slot_start
from backend.app.api.operations import operations_router, dashboard_context
from backend.app.services.haversine import emergency_triage, nearby_hospital_contacts
from backend.app.services.analyzer import analytics_engine
from backend.app.api.reports import report_router
from backend.app.services.visualizer import visualizer_engine
from backend.app.services.scraper import scraper_service
from backend.app.services.auth_service import auth_service
from backend.app.services.public_directory import public_hospitals, public_hospital, visible_hospital
from backend.app.services.hospital_registration import submit_application, applications, review_application
from backend.app.services.export_service import export_service
from backend.app.services.notification_service import notification_service
from backend.app.services.india_discovery import STATES, UNION_TERRITORIES, india_discovery, DiscoveryError, canonical_state

@asynccontextmanager
async def lifespan(app):
    if config.LOAD_OFFICIAL_HOSPITALS:
        from backend.app.services.official_directory import import_hospitals
        await asyncio.to_thread(import_hospitals, db)
    async def sweep():
        while True:
            await asyncio.sleep(30)
            try:
                await asyncio.to_thread(db.expire_pending_appointments)
            except Exception:
                logger.error('Pending booking cleanup failed; it will retry.')
    task=asyncio.create_task(sweep())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


from backend.app.api.account import account_router

app = FastAPI(lifespan=lifespan,title=config.APP_NAME, version=config.APP_VERSION,
              description='Hospital discovery and appointment demonstration')
app.mount('/static', StaticFiles(directory=str(config.STATIC_DIR)), name='static')
templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))
from backend.app.api.verification import verification_router
app.include_router(verification_router)
app.include_router(api_router)
app.include_router(report_router)
app.include_router(operations_router)


def booking_requested_date(value):
    """SQLite timestamps are UTC; display the request date in the app timezone."""
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(ZoneInfo(config.APP_TIMEZONE)).strftime('%d %b %Y')
    except (TypeError, ValueError):
        return 'Date unavailable'


app.include_router(account_router)


def render(request, name, **context):
    status_code = context.pop('status_code', 200)
    user = current_user(request)
    # Lets a private refresh detect sign-out, account changes or staff demotion.
    viewer = f"{user['user_id']}:{user['role']}:{user.get('hospital_id')}" if user else ''
    return templates.TemplateResponse(request=request, name=name,
        context={'current_user':user, 'live_viewer':viewer, 'config':config, **context},
        status_code=status_code, headers={'X-HealthScout-Viewer':viewer})


def redirect(path, **params):
    return RedirectResponse(path + ('?' + urlencode(params) if params else ''), status_code=303)


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    if exc.status_code == 401 and not request.url.path.startswith('/api/'):
        destination = '/admin/login' if request.url.path.startswith('/admin') or request.url.path.startswith('/settings') else '/login'
        return redirect(destination, error='Please sign in to access your account.')
    return JSONResponse({'detail':exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(DatabaseError)
async def database_error(request, exc):
    return JSONResponse({'detail':'The database operation could not be completed.'}, status_code=500)


@app.exception_handler(GeolocationError)
async def geolocation_error(request, exc):
    return JSONResponse({'detail':str(exc)}, status_code=422)


@app.middleware('http')
async def privacy_headers_and_origin_check(request:Request, call_next):
    # Browsers attach Origin/Referer to cross-origin form writes. Keep CLI clients
    # usable without relying on an editable user/appointment cookie for authority.
    if request.method not in {'GET','HEAD','OPTIONS'}:
        origin = request.headers.get('origin') or request.headers.get('referer')
        allowed = {(request.url.scheme,request.url.netloc),
                   (urlsplit(config.PUBLIC_BASE_URL).scheme,urlsplit(config.PUBLIC_BASE_URL).netloc)}
        supplied = urlsplit(origin) if origin else None
        if (supplied and (supplied.scheme,supplied.netloc) not in allowed) or request.headers.get('sec-fetch-site') == 'cross-site':
            return JSONResponse({'detail':'Cross-origin form submissions are not allowed.'},status_code=403)
    response = await call_next(request)
    if not request.url.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['X-Frame-Options'] = 'DENY'
    return response


@app.get('/service-worker.js',include_in_schema=False)
def service_worker():
    return FileResponse(config.STATIC_DIR/'service-worker.js',media_type='text/javascript',
        headers={'Cache-Control':'no-store','Service-Worker-Allowed':'/'})


@app.get('/health',include_in_schema=False)
def health():
    return {'status':'ok'}


@app.get('/',response_class=HTMLResponse)
def gateway_page(request:Request):
    if not current_user(request):
        return redirect('/login')
    return render(request,'gateway.html',kpis=analytics_engine.get_summary_kpis(),
                  districts=db.get_all_districts(),active_page='home')


@app.get('/availability/home',response_class=HTMLResponse)
def public_home_availability(request:Request):
    return render(request,'_home_summary.html',kpis=analytics_engine.get_summary_kpis())


@app.get('/emergency',response_class=HTMLResponse)
def emergency_page(request:Request,lat:Optional[float]=Query(None,ge=-90,le=90,allow_inf_nan=False),
                   lon:Optional[float]=Query(None,ge=-180,le=180,allow_inf_nan=False),
                   district:Optional[str]=None,oxygen_only:bool=False,ventilator_only:bool=False,
                   accuracy:Optional[float]=Query(None,ge=0,le=10000000,allow_inf_nan=False)):
    if (lat is None) != (lon is None):
        raise HTTPException(422, 'Provide both latitude and longitude.')
    district = district.strip() if district else None
    selected = district or ""
    has_origin = lat is not None or bool(district)
    results = emergency_triage(lat,lon,district,4,oxygen_only,ventilator_only) if has_origin else []
    contacts = nearby_hospital_contacts(lat,lon,district) if has_origin and not results else []
    return render(request,'emergency.html',districts=db.get_all_districts(),
        current_lat=lat,current_lon=lon,location_accuracy=accuracy if lat is not None else None,selected_district=selected,
        triage_results=results,nearby_contacts=contacts,has_origin=has_origin,
        oxygen_only=oxygen_only,ventilator_only=ventilator_only,active_page='emergency')


@app.get('/routine',response_class=HTMLResponse)
def routine_page(request:Request,district:str='all',specialty:str='all',only_icu:bool=False,
                 sort_by:str='name',q:Optional[str]=Query(None,max_length=100)):
    q=' '.join(q.split()) if q else None
    hospitals=public_hospitals(district=district,specialty=specialty,
        only_icu_available=only_icu,search_query=q,sort_by=sort_by)
    city_matches=[]
    city_search_unavailable=False
    if q and len(q)>=2:
        try:
            city_matches=india_discovery.search_places(q)[:5]
        except DiscoveryError as exc:
            # A doctor/specialty query need not be a valid city name. A missing
            # catalogue must not prevent searches of registered hospitals.
            city_search_unavailable=exc.status_code>=500
    return render(request,'routine.html',hospitals=hospitals,districts=db.get_all_districts(),
        specialties=db.get_all_specialties(),selected_district=district,selected_specialty=specialty,
        only_icu=only_icu,sort_by=sort_by,search_query=q,active_page='routine',
        city_matches=city_matches,city_search_unavailable=city_search_unavailable)


@app.get('/map', response_class=HTMLResponse)
def india_map_page(request: Request, hospital_id: Optional[int] = None,
                   city:Optional[str]=Query(None,min_length=2,max_length=100),
                   state:str=Query('all',max_length=100)):
    selected_state='all' if state=='all' else canonical_state(state)
    if not selected_state:
        raise HTTPException(422,'Choose a valid Indian state or union territory.')
    # An explicit public projection: no account, appointment or patient fields.
    hospitals = public_hospitals()
    if hospital_id is not None and not any(h.id == hospital_id for h in hospitals):
        raise HTTPException(404, 'Hospital not found')
    directory = []
    for hospital in hospitals:
        bed = hospital.bed_status
        valid_until = None
        if bed and bed.is_usable:
            observed = datetime.fromisoformat(bed.last_updated)
            if observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            valid_until = observed.timestamp() + config.BED_MAX_AGE_MINUTES * 60
        directory.append(dict(id=hospital.id, name=hospital.name, address=hospital.address,
            directory_source=hospital.directory_source,
            identity_reviewed=bool(hospital.is_verified and (not bed or bed.data_source!='demo')),
            state=hospital.state, district=hospital.district, latitude=hospital.latitude,
            longitude=hospital.longitude, source='Sample directory' if bed and bed.data_source=='demo' else 'HealthScout directory',
            data_source=bed.data_source if bed else 'unknown',
            available_icu_beds=bed.available_icu_beds if bed and bed.is_usable else None,
            available_general_beds=bed.available_general_beds if bed and bed.is_usable else None,
            bed_updated=bed.last_updated if bed else None, census_valid_until=valid_until,
            detail_url=f'/hospitals/{hospital.id}'))
    try:
        public_catalog = india_discovery.catalog_info()
    except DiscoveryError:
        public_catalog = None
    official = [h for h in hospitals if h.directory_source]
    covered = {h.state for h in official}
    official_coverage = dict(hospitals=len(official), cities=len({(h.district,h.state) for h in official}),
        states=len(covered.intersection(STATES)), union_territories=len(covered.intersection(UNION_TERRITORIES)))
    return render(request, 'india_map.html', states=STATES, union_territories=UNION_TERRITORIES,
        directory=directory, focused_hospital=hospital_id, public_catalog=public_catalog,
        official_coverage=official_coverage, active_page='map',
        initial_city=' '.join(city.split()) if city else '',initial_state=selected_state)



def booking_assets(appointment, hospital=None):
    hospital = hospital or db.get_hospital_by_id(appointment.hospital_id)
    doctor = next((d for d in hospital.doctors if d.id==appointment.doctor_id),None)
    fee = appointment.consultation_fee
    common = dict(appointment=appointment,hospital_name=hospital.name,
        doctor_name=appointment.doctor_name or 'Doctor',specialty=appointment.doctor_specialty or 'Specialist',
        fee=fee if fee is not None else 0)
    return dict(hospital=hospital,doctor=doctor,
        qr_code_base64=export_service.generate_appointment_qr_base64(
            appointment.id,hospital.name,appointment.doctor_name or 'Doctor',appointment.patient_name,
            status=appointment.status.value),
        whatsapp_url=notification_service.generate_whatsapp_share_url(**common),
        whatsapp_direct_url=notification_service.generate_whatsapp_share_url(**common,phone=appointment.patient_phone))


@app.get('/hospitals/{hospital_id}',response_class=HTMLResponse)
def hospital_detail_page(request:Request,hospital_id:int,booked:Optional[int]=None,
                         app_id:Optional[int]=None,err:Optional[str]=None,auto_whatsapp:int=0,show_sample:bool=False):
    hospital=db.get_hospital_by_id(hospital_id)
    if not hospital or not visible_hospital(hospital):
        raise HTTPException(404,'Hospital is not in the reviewed patient directory')
    hospital=public_hospital(hospital)
    appointment=None
    assets=dict(qr_code_base64=None,whatsapp_url=None,whatsapp_direct_url=None)
    if booked and app_id:
        appointment=accessible_appointment(require_user(request),app_id,hospital_id)
        generated=booking_assets(appointment,hospital)
        assets={key:generated[key] for key in assets}
    return render(request,'hospital_detail.html',hospital=hospital,booked=bool(appointment),app_id=app_id,
        app_obj=appointment,error_message=err,auto_whatsapp=0,active_page='routine',show_sample=bool(config.DEMO_MODE and show_sample),**assets)


@app.post('/appointments')
def handle_create_appointment(request:Request,hospital_id:int=Form(...),doctor_id:int=Form(...),
    patient_name:str=Form(...),patient_phone:str=Form(...),patient_email:Optional[str]=Form(None),
    appointment_date:str=Form(...),time_slot:str=Form(...),reason:str=Form(...)):
    user=require_user(request)
    try:
        appointment=create_booking(user_id=user['user_id'],hospital_id=hospital_id,doctor_id=doctor_id,
            patient_name=patient_name,patient_phone=patient_phone,patient_email=patient_email,
            appointment_date=appointment_date,time_slot=time_slot,reason=reason)
    except (ValueError,LookupError) as exc:
        return redirect(f'/hospitals/{hospital_id}',err=str(exc))
    # No outgoing messages: users can deliberately share their own booking.
    return redirect(f'/hospitals/{hospital_id}',booked=1,app_id=appointment.id)


@app.get('/appointments/{appointment_id}/slip',response_class=HTMLResponse)
def appointment_slip_page(request:Request,appointment_id:int,auto_whatsapp:int=0):
    appointment=accessible_appointment(require_user(request),appointment_id)
    return render(request,'appointment_slip.html',appointment=appointment,auto_whatsapp=0,
                  **booking_assets(appointment))


@app.get('/my-bookings',response_class=HTMLResponse)
def my_bookings_page(request:Request,phone:Optional[str]=None,msg:Optional[str]=None):
    user=require_user(request)
    # An optional phone query can narrow your own records; it never expands scope.
    appointments=db.get_all_appointments(limit=100,patient_phone=phone or None,user_id=user['user_id'])
    enhanced=[]
    for appointment in appointments:
        assets=booking_assets(appointment)
        enhanced.append(dict(appointment=appointment,requested_date=booking_requested_date(appointment.created_at),hospital=assets['hospital'],
            hospital_name=assets['hospital'].name,doctor_name=appointment.doctor_name,
            qr_code_base64=assets['qr_code_base64'],whatsapp_direct_url=assets['whatsapp_direct_url'],
            whatsapp_share_url=assets['whatsapp_url']))
    return render(request,'my_bookings.html',enhanced_appointments=enhanced,phone_filter=phone,
        last_appointment_id=None,message=msg,active_page='my_bookings')


@app.post('/appointments/{appointment_id}/cancel')
def handle_cancel_appointment(request:Request,appointment_id:int):
    user=require_user(request)
    appointment=accessible_appointment(user,appointment_id)
    try:
        db.update_appointment_status(appointment.id,'cancelled',actor_user_id=user['user_id'])
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc
    return redirect('/my-bookings',msg='Appointment cancelled.')


@app.get('/api/v1/appointments/latest')
def api_get_latest_appointment(request:Request):
    user=require_user(request)
    now=local_now()
    upcoming=[]
    for appointment in db.get_all_appointments(limit=1000,user_id=user['user_id']):
        if appointment.status.value not in {'pending','confirmed'}:
            continue
        try:
            start=datetime.combine(datetime.fromisoformat(appointment.appointment_date).date(),
                slot_start(appointment.time_slot),tzinfo=ZoneInfo(config.APP_TIMEZONE))
        except (ValueError,KeyError):
            continue
        if start>now:
            upcoming.append(appointment)
    if not upcoming:
        return {'active':False}
    appointment=upcoming[0]
    assets=booking_assets(appointment)
    return dict(active=True,id=appointment.id,patient_name=appointment.patient_name,
        hospital_name=appointment.hospital_name,doctor_name=appointment.doctor_name,
        specialty=appointment.doctor_specialty,date=appointment.appointment_date,
        time_slot=appointment.time_slot,status=appointment.status.value,
        slip_url=f'/appointments/{appointment.id}/slip',whatsapp_url=assets['whatsapp_direct_url'])


@app.get('/analytics',response_class=HTMLResponse)
def analytics_page(request:Request):
    return render(request,'analytics.html',active_page='analytics')


@app.get('/admin',response_class=HTMLResponse)
def admin_page(request:Request,msg:Optional[str]=None,hospital_id:Optional[int]=None,tab:str='overview'):
    context=dashboard_context(require_staff(request),hospital_id,tab)
    context['message']=msg
    return render(request,'operations.html',**context)


@app.post('/admin/update-beds')
def admin_update_beds(request:Request,hospital_id:int=Form(...),available_icu:int=Form(...),
                      available_general:int=Form(...),total_icu:Optional[int]=Form(None),
                      total_general:Optional[int]=Form(None),oxygen_available:Optional[bool]=Form(None),
                      ventilator_available:Optional[bool]=Form(None),
                      cleaning_icu_beds:Optional[int]=Form(None),cleaning_general_beds:Optional[int]=Form(None),
                      maintenance_icu_beds:Optional[int]=Form(None),maintenance_general_beds:Optional[int]=Form(None),
                      expected_revision:Optional[int]=Form(None)):
    user=require_beds(request)
    check_hospital_access(user,hospital_id)
    try:
        updated=db.update_bed_counts(hospital_id,available_icu,available_general,total_icu,total_general,
            oxygen_available=oxygen_available,ventilator_available=ventilator_available,
            actor_user_id=user['user_id'],expected_revision=expected_revision,cleaning_icu_beds=cleaning_icu_beds,cleaning_general_beds=cleaning_general_beds,
            maintenance_icu_beds=maintenance_icu_beds,maintenance_general_beds=maintenance_general_beds)
    except ValueError as exc:
        context=dashboard_context(user,hospital_id,'beds');context['error']=str(exc)
        return render(request,'operations.html',status_code=400,**context)
    if not updated:
        raise HTTPException(404,'Hospital bed record not found')
    return redirect('/admin/workspace',hospital_id=hospital_id,tab='beds',msg='Bed census updated.')


@app.post('/admin/appointments/{appointment_id}/status')
def admin_appointment_status(request:Request,appointment_id:int,status:str=Form(...)):
    user=require_appointments(request)
    appointment=accessible_appointment(user,appointment_id)
    check_hospital_access(user,appointment.hospital_id)
    try:
        db.update_appointment_status(appointment.id,status,actor_user_id=user['user_id'])
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc
    return redirect('/admin/workspace',hospital_id=appointment.hospital_id,tab='appointments',msg='Appointment status updated.')


@app.post('/admin/trigger-scrape')
def admin_trigger_scrape(request:Request):
    require_superadmin(request)
    try:
        results=scraper_service.run_concurrent_scraping()
    except ScrapingError as exc:
        raise HTTPException(409,str(exc)) from exc
    count=sum(result['status']=='SUCCESS' for result in results)
    return redirect('/admin',msg=f'Scraper finished: {count} complete updates from {len(results)} targets.')


def set_session_cookie(response,user):
    response.set_cookie(config.SESSION_COOKIE_NAME,auth_service.create_session(user),
        max_age=config.ACCESS_TOKEN_EXPIRE_MINUTES*60,httponly=True,samesite='lax',secure=config.COOKIE_SECURE)
    response.delete_cookie('hs_last_appointment_id')
    return response


@app.get('/register',response_class=HTMLResponse)
def register_page(request:Request,hospital:bool=False):
    if current_user(request):
        return redirect('/')
    return render(request,'login.html',error=None,is_register=True,hospital_onboarding=hospital)


@app.post('/register')
def handle_register(request:Request,username:str=Form(...),email:str=Form(...),
                    password:str=Form(...),full_name:str=Form(...),intent:str=Form('citizen')):
    if current_user(request):
        return redirect('/hospital-registration' if intent=='hospital' else '/')
    try:
        user=auth_service.register_citizen(username,email,password,full_name)
    except (AuthenticationError,ValueError) as exc:
        return render(request,'login.html',error=str(exc),is_register=True,hospital_onboarding=intent=='hospital',
                      registration_values={'full_name':full_name[:120], 'email':email[:254], 'username':username[:64]},status_code=400)
    auth_service.revoke_session(request.cookies.get(config.SESSION_COOKIE_NAME))
    return set_session_cookie(redirect('/hospital-registration' if intent=='hospital' else '/'),user)


@app.get('/login',response_class=HTMLResponse)
def login_page(request:Request,error:Optional[str]=None,hospital:bool=False):
    user = current_user(request)
    if user:
        return redirect('/admin' if user['role'] in STAFF_ROLES else '/')
    return render(request,'login.html',error=error,is_register=False,hospital_onboarding=hospital)


@app.post('/login')
def handle_login(request:Request,username:str=Form(...),password:str=Form(...),intent:str=Form('citizen')):
    user=auth_service.authenticate_user(username,password)
    if not user:
        return render(request,'login.html',error='Invalid username, email or password.',is_register=False,hospital_onboarding=intent=='hospital',login_identifier=username[:254],status_code=401)
    auth_service.revoke_session(request.cookies.get(config.SESSION_COOKIE_NAME))
    destination='/admin' if user.role.value in STAFF_ROLES else ('/hospital-registration' if intent=='hospital' else '/')
    return set_session_cookie(redirect(destination),user)


@app.get('/admin/login', response_class=HTMLResponse)
def admin_login_page(request:Request, error:Optional[str]=None):
    user = current_user(request)
    if user and user['role'] in STAFF_ROLES and (user['role']=='superadmin' or user['hospital_id'] is not None):
        return redirect('/admin')
    return render(request, 'admin_login.html', error=error, active_page='staff_login')


@app.post('/admin/login')
def handle_admin_login(request:Request, username:str=Form(...), password:str=Form(...)):
    user = auth_service.authenticate_user(username, password)
    if not user:
        return render(request, 'admin_login.html', error='Invalid username, email or password.', active_page='staff_login', status_code=401)
    if user.role.value not in STAFF_ROLES or (user.role.value!='superadmin' and user.hospital_id is None):
        return render(request, 'admin_login.html', error='An approved staff account with hospital access is required. Citizen accounts cannot enter this portal.', active_page='staff_login', status_code=403)
    auth_service.revoke_session(request.cookies.get(config.SESSION_COOKIE_NAME))
    return set_session_cookie(redirect('/admin'), user)


@app.get('/hospital-registration',response_class=HTMLResponse)
def hospital_registration_page(request:Request,msg:Optional[str]=None):
    user=current_user(request)
    return render(request,'hospital_registration.html',hospitals=public_hospitals(),
        applications=applications(user['user_id']) if user else [],
        states=sorted((*STATES,*UNION_TERRITORIES)),message=msg,error=None)


@app.post('/hospital-registration')
async def hospital_registration_submit(request:Request):
    user=require_user(request)
    data=await request.form()
    try:
        submit_application(user['user_id'],data)
    except ValueError as exc:
        return render(request,'hospital_registration.html',hospitals=public_hospitals(),
            applications=applications(user['user_id']),states=sorted((*STATES,*UNION_TERRITORIES)),
            message=None,error=str(exc),values=data,status_code=400)
    return redirect('/hospital-registration',msg='Application received. Staff access starts only after superadmin approval.')


@app.get('/admin/registrations',response_class=HTMLResponse)
def hospital_applications_page(request:Request,msg:Optional[str]=None):
    require_superadmin(request)
    return render(request,'hospital_applications.html',applications=applications(),message=msg)


@app.post('/admin/registrations/{application_id}/review')
def hospital_application_review(request:Request,application_id:int,decision:str=Form(...),
                                note:str=Form(...),verified:bool=Form(False),staff_role:str=Form("receptionist"),
                                latitude:Optional[str]=Form(None),longitude:Optional[str]=Form(None),
                                source_url:str=Form(""),authority_reference:str=Form(""),evidence_confirmed:bool=Form(False)):
    user=require_superadmin(request)
    try:
        review_application(application_id,user['user_id'],decision,note,verified,staff_role,latitude,longitude,
                           source_url,authority_reference,evidence_confirmed)
    except ValueError as exc:
        return redirect('/admin/registrations',msg=str(exc))
    return redirect('/admin/registrations',msg=f'Application {decision}.')


@app.get('/logout')
def logout_confirmation(request:Request):
    return HTMLResponse('<!doctype html><html><body><form method="post" action="/logout"><button>Sign out</button></form></body></html>')


@app.post('/logout')
def handle_logout(request:Request):
    auth_service.revoke_session(request.cookies.get(config.SESSION_COOKIE_NAME))
    response=redirect('/')
    response.delete_cookie(config.SESSION_COOKIE_NAME,secure=config.COOKIE_SECURE,httponly=True,samesite='lax')
    response.delete_cookie('hs_last_appointment_id')
    return response


@app.get('/settings',response_class=HTMLResponse)
def settings_page(request:Request):
    require_superadmin(request)
    return render(request,'settings.html',scrape_logs=db.get_recent_scrape_logs(10))


@app.get('/settings/backup-json')
def download_backup_json(request:Request):
    require_superadmin(request)
    return Response(json.dumps(db.export_database_json(),indent=2),media_type='application/json',
        headers={'Content-Disposition':'attachment; filename=healthscout_directory_export.json'})


if __name__=='__main__':
    import uvicorn
    uvicorn.run('backend.main:app',host=config.HOST,port=config.PORT,reload=config.DEBUG)
