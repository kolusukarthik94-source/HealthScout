"""Private verification screens; all writes repeat permission checks in the transaction."""
from fastapi import APIRouter, Request, Form, File, UploadFile
from fastapi.responses import RedirectResponse
from backend.app.models.database import db
from backend.app.services.access import require_user, require_permission, require_superadmin, check_hospital_access
from backend.app.services import staff_verification as service

verification_router=APIRouter()


def render(request,name,**context):
    from backend.main import render as page
    return page(request,name,**context)


def management_page(request,hospital_id=None,message=None,error=None,status_code=200):
    user=require_permission(request,'team')
    with db.get_connection() as conn:
        hospitals=[dict(r) for r in conn.execute('SELECT id,name FROM hospitals ORDER BY name')]
        if user['role']!='superadmin': hospitals=[h for h in hospitals if h['id']==user['hospital_id']]
        hospital_id=hospital_id or (hospitals[0]['id'] if hospitals else None)
        check_hospital_access(user,hospital_id)
        hospital=next((h for h in hospitals if h['id']==hospital_id),None)
        verification=conn.execute('SELECT * FROM hospital_verifications WHERE hospital_id=?',(hospital_id,)).fetchone()
        roster=[dict(r) for r in conn.execute('SELECT * FROM staff_roster WHERE hospital_id=? ORDER BY active DESC,full_name',(hospital_id,))]
    return render(request,'staff_management.html',hospitals=hospitals,hospital=hospital,
                  verification=verification,roster=roster,message=message,error=error,status_code=status_code)


@verification_router.get('/admin/verification')
def management(request:Request,hospital_id:int|None=None):
    return management_page(request,hospital_id)


@verification_router.post('/admin/verification')
def verify_hospital(request:Request,hospital_id:int=Form(...),registration_number:str=Form(...,max_length=100),
                    source_url:str=Form(...,max_length=1000),authority_reference:str=Form(...,max_length=1000),
                    evidence_confirmed:bool=Form(False)):
    user=require_superadmin(request)
    try:
        with db.get_connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            service.record_verification(conn,user['user_id'],hospital_id,registration_number,source_url,authority_reference,evidence_confirmed)
    except ValueError as exc:
        return management_page(request,hospital_id,error=str(exc),status_code=400)
    return management_page(request,hospital_id,message='Verification evidence recorded. The hospital can now upload its staff list.')


@verification_router.post('/admin/verification/roster')
async def upload_roster(request:Request,hospital_id:int=Form(...),file:UploadFile=File(...)):
    user=require_permission(request,'team');check_hospital_access(user,hospital_id)
    raw=await file.read(100001)
    await file.close()
    try:
        count=service.import_roster(user['user_id'],hospital_id,raw)
    except ValueError as exc:
        return management_page(request,hospital_id,error=str(exc),status_code=400)
    return management_page(request,hospital_id,message=f'{count} staff records imported. No access is granted until email verification.')


@verification_router.post('/admin/verification/roster/{roster_id}/revoke')
def revoke(request:Request,roster_id:int,hospital_id:int=Form(...)):
    user=require_permission(request,'team');check_hospital_access(user,hospital_id)
    try:
        service.revoke_roster(user['user_id'],hospital_id,roster_id)
    except ValueError as exc:
        return management_page(request,hospital_id,error=str(exc),status_code=400)
    return management_page(request,hospital_id,message='Staff-list entry revoked; associated staff sessions have been signed out.')


def staff_page(request,error=None,message=None,complete=False,status_code=200):
    require_user(request)
    with db.get_connection() as conn:
        hospitals=[dict(r) for r in conn.execute('SELECT h.id,h.name FROM hospitals h JOIN hospital_verifications v ON v.hospital_id=h.id ORDER BY h.name')]
    return render(request,'staff_verification.html',hospitals=hospitals,error=error,message=message,
                  complete=complete,mail_ready=service.mail_ready(),status_code=status_code)


@verification_router.get('/staff-verification')
def staff_start(request:Request):
    return staff_page(request)


@verification_router.post('/staff-verification/request')
def send_code(request:Request,hospital_id:int=Form(...),employee_id:str=Form(...,max_length=64),email:str=Form(...,max_length=254)):
    user=require_user(request)
    try:
        service.request_otp(user['user_id'],hospital_id,employee_id,email)
    except ValueError as exc:
        return staff_page(request,error=str(exc),status_code=400)
    return staff_page(request,message='Code sent to the work email matched in your hospital staff list. Check your inbox and spam folder.')


@verification_router.post('/staff-verification/confirm')
def verify_code(request:Request,code:str=Form(...,max_length=20)):
    user=require_user(request)
    try:
        service.confirm_otp(user['user_id'],code.strip())
    except ValueError as exc:
        return staff_page(request,error=str(exc),status_code=400)
    # Sessions were revoked when the role changed; sign in again with the existing password.
    return RedirectResponse('/admin/login?verified=1',status_code=303)
