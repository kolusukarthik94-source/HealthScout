"""Hospital onboarding: applicants stay citizens until a reviewed, atomic approval."""
from backend.utils.contact_validation import normalize_phone
import json
import math
import re
from datetime import datetime, timezone
from backend.app.models.database import db
from backend.app.services.india_discovery import STATES, UNION_TERRITORIES


def text_field(data, key, minimum=2, maximum=120):
    value = str(data.get(key, '')).strip()
    if not minimum <= len(value) <= maximum:
        raise ValueError(f'{key.replace("_", " ").capitalize()} must contain {minimum}–{maximum} characters.')
    return value


def submit_application(user_id, data):
    kind = data.get('kind')
    details = {'contact_role': text_field(data, 'contact_role', 2, 160),
               'contact_phone': normalize_phone(data.get('contact_phone'))}
    hospital_id = None
    if kind == 'hospital':
        for key, minimum, maximum in [('name', 2, 160), ('code', 3, 32), ('address', 5, 300),
                                      ('district', 2, 100), ('state', 2, 100),
                                      ('registration_number', 3, 100)]:
            details[key] = text_field(data, key, minimum, maximum)
        details['code'] = details['code'].upper()
        if not re.fullmatch(r'[A-Z0-9_-]{3,32}', details['code']):
            raise ValueError('Hospital code must use 3–32 letters, numbers, hyphens or underscores.')
        details['phone'] = normalize_phone(data.get('phone'), hospital=True)
        if details['state'] not in (*STATES, *UNION_TERRITORIES):
            raise ValueError('Choose an Indian state or union territory.')
        for key, lower, upper in [('latitude', 6, 38), ('longitude', 68, 98)]:
            if not data.get('latitude') and not data.get('longitude'):
                break
            try:
                value = float(data.get(key, ''))
            except (TypeError, ValueError):
                raise ValueError(f'Enter a valid {key}.') from None
            if not math.isfinite(value) or not lower <= value <= upper:
                raise ValueError(f'{key.capitalize()} must be between {lower} and {upper} for an Indian location.')
            details[key] = value
        for key in ('total_icu', 'total_general'):
            raw = str(data.get(key, ''))
            if not re.fullmatch(r'\d{1,6}', raw) or int(raw) > 100000:
                raise ValueError('Capacity must be a whole number between 0 and 100000.')
            details[key] = int(raw)
        if details['total_icu'] + details['total_general'] == 0:
            raise ValueError('Enter at least one bed of hospital capacity.')
    elif kind == 'staff':
        raise ValueError('Join through staff-list matching and email verification below.')
    else:
        raise ValueError('Choose hospital registration or staff access.')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        user = conn.execute('SELECT role,hospital_id FROM users WHERE id=?', (user_id,)).fetchone()
        if not user or user['role'] != 'citizen' or user['hospital_id'] is not None:
            raise ValueError('This account already has staff access. Use the staff portal.')
        if conn.execute("SELECT 1 FROM hospital_applications WHERE user_id=? AND status='pending'", (user_id,)).fetchone():
            raise ValueError('You already have a pending application. Wait for its review.')
        if kind == 'hospital' and conn.execute('SELECT 1 FROM hospitals WHERE UPPER(code)=?', (details['code'],)).fetchone():
            raise ValueError('That hospital code is registered. Request staff access for the existing hospital.')
        if kind == 'staff' and not conn.execute('SELECT 1 FROM hospitals WHERE id=?', (hospital_id,)).fetchone():
            raise ValueError('Hospital not found.')
        return conn.execute('''INSERT INTO hospital_applications(user_id,kind,details,hospital_id)
            VALUES (?,?,?,?)''', (user_id, kind, json.dumps(details), hospital_id)).lastrowid


def applications(user_id=None):
    # This service is called only by the applicant page or the superadmin review route.
    query = '''SELECT a.*,u.username,u.full_name,u.email,h.name AS hospital_name
        FROM hospital_applications a JOIN users u ON u.id=a.user_id
        LEFT JOIN hospitals h ON h.id=a.hospital_id'''
    with db.get_connection() as conn:
        rows = conn.execute(query + (' WHERE a.user_id=?' if user_id is not None else '') +
                            ' ORDER BY a.id DESC', (user_id,) if user_id is not None else ()).fetchall()
        return [dict(row, details=json.loads(row['details'])) for row in rows]


def review_application(application_id, reviewer_id, decision, note, verified=False, staff_role="receptionist", latitude=None, longitude=None, source_url="", authority_reference="", evidence_confirmed=False):
    if staff_role not in ("hospital_admin","receptionist","bed_operator"):
        raise ValueError("Choose a valid staff role.")
    if decision not in {'approved', 'rejected'}:
        raise ValueError('Choose approve or reject.')
    note = note.strip()
    if not 5 <= len(note) <= 500:
        raise ValueError('Enter a review note between 5 and 500 characters.')
    if decision == 'approved' and not verified:
        raise ValueError('Verify hospital identity and the applicant’s authority before approving.')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        reviewer = conn.execute('SELECT role,is_active FROM users WHERE id=?', (reviewer_id,)).fetchone()
        if not reviewer or not reviewer['is_active'] or reviewer['role'] != 'superadmin':
            raise ValueError('Only the superadmin can approve hospital or staff access.')
        row = conn.execute('SELECT * FROM hospital_applications WHERE id=?', (application_id,)).fetchone()
        if not row:
            raise ValueError('Application not found.')
        if row['status'] != 'pending':
            raise ValueError('This application has already been reviewed.')
        hospital_id = row['hospital_id']
        if decision == 'approved':
            applicant = conn.execute('SELECT * FROM users WHERE id=?', (row['user_id'],)).fetchone()
            if not applicant['is_active'] or applicant['role'] != 'citizen' or applicant['hospital_id'] is not None:
                raise ValueError('The applicant already has staff permissions; no change was made.')
            if row['kind'] == 'staff':
                raise ValueError('Staff must use staff-list matching and email OTP. Reject this legacy request first.')
            details = json.loads(row['details'])
            if row['kind'] == 'hospital':
                # Applicants can omit coordinates; approval still needs a verified map location.
                for key, supplied, lower, upper in [('latitude', latitude, 6, 38), ('longitude', longitude, 68, 98)]:
                    try:
                        value = float(supplied if supplied not in (None, '') else details.get(key))
                    except (TypeError, ValueError):
                        raise ValueError('Verify and enter the hospital location before approving.') from None
                    if not math.isfinite(value) or not lower <= value <= upper:
                        raise ValueError(f'{key.capitalize()} must be between {lower} and {upper}.')
                    details[key] = value
                conn.execute('UPDATE hospital_applications SET details=? WHERE id=?',
                             (json.dumps(details), application_id))
                if conn.execute('SELECT 1 FROM hospitals WHERE UPPER(code)=?', (details['code'],)).fetchone():
                    raise ValueError('That hospital code already exists. Reject the duplicate and ask for a staff application.')
                hospital_id = conn.execute('''INSERT INTO hospitals
                    (name,code,address,district,state,latitude,longitude,phone,emergency_phone,email,rating,is_verified)
                    VALUES (?,?,?,?,?,?,?,?,?,?,NULL,1)''', tuple(details[k] for k in
                    ('name','code','address','district','state','latitude','longitude','phone')) +
                    (details['phone'], None)).lastrowid
                from backend.app.services.staff_verification import record_verification
                record_verification(conn, reviewer_id, hospital_id, details['registration_number'],
                                    source_url, authority_reference, evidence_confirmed)
                # Capacity is not an observation. Never display invented availability.
                conn.execute('''INSERT INTO bed_status(hospital_id,total_icu_beds,total_general_beds,
                    oxygen_available,ventilator_available,last_updated,data_source)
                    VALUES (?,?,?,0,0,'unknown','unknown')''',
                    (hospital_id, details['total_icu'], details['total_general']))
            elif not conn.execute('SELECT 1 FROM hospitals WHERE id=?', (hospital_id,)).fetchone():
                raise ValueError('Hospital no longer exists.')
            conn.execute("UPDATE users SET role=?,hospital_id=? WHERE id=?",
                         ("hospital_admin" if row["kind"]=="hospital" else staff_role,hospital_id, row["user_id"]))
        conn.execute('''UPDATE hospital_applications SET status=?,hospital_id=?,reviewed_by=?,
            review_note=?,reviewed_at=? WHERE id=?''', (decision, hospital_id, reviewer_id, note,
            datetime.now(timezone.utc).isoformat(), application_id))
