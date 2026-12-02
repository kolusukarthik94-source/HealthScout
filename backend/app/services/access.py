"""Server-side permissions shared by pages, APIs and database writes."""
from fastapi import HTTPException, Request
from backend.config import config
from backend.app.models.database import db
from backend.app.services.auth_service import auth_service

PERMISSIONS = {
    'beds': {'superadmin','hospital_admin','bed_operator'},
    'appointments': {'superadmin','hospital_admin','receptionist'},
    'doctors': {'superadmin','hospital_admin'},
    'team': {'superadmin','hospital_admin'},
}
STAFF_ROLES = set().union(*PERMISSIONS.values())


def current_user(request:Request):
    return auth_service.verify_session(request.cookies.get(config.SESSION_COOKIE_NAME))


def require_user(request:Request):
    user=current_user(request)
    if not user:
        raise HTTPException(401,'Sign in to continue.')
    return user


def can(user, permission):
    return bool(user and user['role'] in PERMISSIONS.get(permission,set()) and
                (user['role']=='superadmin' or user['hospital_id'] is not None))


def require_staff(request:Request):
    user=require_user(request)
    if user['role'] not in STAFF_ROLES:
        raise HTTPException(403,'Hospital staff access is required.')
    if user['role']!='superadmin' and user['hospital_id'] is None:
        raise HTTPException(403,'No hospital is assigned to this staff account.')
    return user


def require_permission(request, permission):
    user=require_staff(request)
    if not can(user,permission):
        raise HTTPException(403,'Your staff role does not allow this action.')
    return user


def require_beds(request:Request):
    return require_permission(request,'beds')


def require_appointments(request:Request):
    return require_permission(request,'appointments')


def require_superadmin(request:Request):
    user=require_staff(request)
    if user['role']!='superadmin':
        raise HTTPException(403,'Superadministrator access is required.')
    return user


def check_hospital_access(user,hospital_id):
    if user['role']=='superadmin':
        return
    if user['role'] not in STAFF_ROLES or user['hospital_id']!=hospital_id:
        raise HTTPException(403,'You cannot manage this hospital.')


def authorize_actor(conn, actor_id, hospital_id, permission):
    """Recheck current permissions inside the write transaction, after acquiring its lock."""
    actor=conn.execute('SELECT * FROM users WHERE id=? AND is_active=1',(actor_id,)).fetchone()
    if not actor or not can(actor,permission) or (actor['role']!='superadmin' and actor['hospital_id']!=hospital_id):
        raise ValueError('Your account cannot perform this action for this hospital.')
    return actor


def accessible_appointment(user,appointment_id,hospital_id=None):
    appointment=db.get_appointment_by_id(appointment_id)
    if not appointment or (hospital_id is not None and appointment.hospital_id!=hospital_id):
        raise HTTPException(404,'Appointment not found.')
    owner=appointment.user_id==user['user_id']
    staff=can(user,'appointments') and (user['role']=='superadmin' or user['hospital_id']==appointment.hospital_id)
    if not (owner or staff):
        raise HTTPException(404,'Appointment not found.')
    return appointment


def staff_appointments(user,limit=1000):
    if not can(user,'appointments'):
        raise HTTPException(403,'Your staff role cannot access patient appointments.')
    return db.get_all_appointments(limit=limit,hospital_id=None if user['role']=='superadmin' else user['hospital_id'])
