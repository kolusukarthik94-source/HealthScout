"""Official-source review records, private staff rosters and single-use email OTPs."""
import csv
import hashlib
import hmac
import io
import re
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage
from urllib.parse import urlsplit
from backend.config import config
from backend.app.models.database import db
from backend.app.services.access import authorize_actor
from backend.utils.contact_validation import validate_email, validate_name


def audit(conn, actor, hospital, action, details):
    import json
    conn.execute('INSERT INTO operations_audit(actor_user_id,hospital_id,action,details) VALUES(?,?,?,?)',
                 (actor, hospital, action, json.dumps(details)))


def evidence(registration_number, source_url, authority_reference, confirmed):
    registration_number = str(registration_number or '').strip()
    source_url = str(source_url or '').strip()
    authority_reference = str(authority_reference or '').strip()
    try:
        url = urlsplit(source_url)
        host = (url.hostname or '').lower()
        valid = (url.scheme == 'https' and not url.username and not url.password
                 and url.port in (None,443) and (host.endswith('.gov.in') or host.endswith('.nic.in')))
    except ValueError:
        valid = False
    if not valid or len(source_url) > 1000:
        raise ValueError('Enter the HTTPS official registry record URL on a .gov.in or .nic.in site.')
    if not 3 <= len(registration_number) <= 100 or not 10 <= len(authority_reference) <= 1000:
        raise ValueError('Record the registration number and reviewed management-authority evidence reference.')
    if not confirmed:
        raise ValueError('Confirm the official record matches the registration number, name, address and management authority.')
    return registration_number, source_url, authority_reference


def record_verification(conn, actor_id, hospital_id, registration_number, source_url, authority_reference, confirmed):
    actor = conn.execute('SELECT role,is_active FROM users WHERE id=?',(actor_id,)).fetchone()
    if not actor or not actor['is_active'] or actor['role'] != 'superadmin':
        raise ValueError('Only a superadmin can record hospital verification.')
    values = evidence(registration_number, source_url, authority_reference, confirmed)
    if not conn.execute('SELECT 1 FROM hospitals WHERE id=?',(hospital_id,)).fetchone():
        raise ValueError('Hospital not found.')
    conn.execute('''INSERT INTO hospital_verifications(hospital_id,registration_number,source_url,authority_reference,reviewed_by)
        VALUES(?,?,?,?,?) ON CONFLICT(hospital_id) DO UPDATE SET registration_number=excluded.registration_number,
        source_url=excluded.source_url,authority_reference=excluded.authority_reference,
        reviewed_by=excluded.reviewed_by,reviewed_at=CURRENT_TIMESTAMP''',(hospital_id,*values,actor_id))
    audit(conn,actor_id,hospital_id,'hospital_verification',dict(registration_number=values[0],source_url=values[1],authority_reference=values[2]))


def verified_team_actor(conn, actor_id, hospital_id):
    authorize_actor(conn,actor_id,hospital_id,'team')
    if not conn.execute('SELECT 1 FROM hospital_verifications WHERE hospital_id=?',(hospital_id,)).fetchone():
        raise ValueError('A superadmin must record official-source and management-authority verification first.')


def import_roster(actor_id, hospital_id, raw):
    if len(raw) > 100000:
        raise ValueError('Upload a CSV smaller than 100 KB, with at most 500 staff.')
    try:
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        if reader.fieldnames != ['employee_id','full_name','email','role']:
            raise ValueError('CSV columns must be: employee_id,full_name,email,role')
        rows=[]; employees=set(); emails=set()
        for row in reader:
            if len(rows)>=500 or None in row or any(v is None for v in row.values()):
                raise ValueError('Invalid CSV row or more than 500 staff.')
            employee=row['employee_id'].strip().upper()
            name=validate_name(row['full_name'],label='Staff name')
            email=validate_email(row['email'],required=True).lower()
            role=row['role'].strip()
            if not re.fullmatch(r'[A-Z0-9_-]{2,64}',employee) or role not in ('receptionist','bed_operator'):
                raise ValueError('Use a 2–64 character employee ID and receptionist or bed_operator role.')
            if employee in employees or email in emails:
                raise ValueError('Duplicate employee ID or email in the CSV. No rows imported.')
            employees.add(employee); emails.add(email)
            rows.append((hospital_id,employee,name,email,role,actor_id))
    except (UnicodeError,csv.Error) as exc:
        raise ValueError('Upload a valid UTF-8 CSV file.') from exc
    if not rows:
        raise ValueError('The CSV has no staff rows.')
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        verified_team_actor(conn,actor_id,hospital_id)
        for row in rows:
            if conn.execute('SELECT 1 FROM staff_roster WHERE hospital_id=? AND (employee_id=? OR email=?)',
                            (hospital_id,row[1],row[3])).fetchone():
                raise ValueError('An employee ID or email is already on this hospital roster. No rows imported.')
        conn.executemany('INSERT INTO staff_roster(hospital_id,employee_id,full_name,email,role,uploaded_by) VALUES(?,?,?,?,?,?)',rows)
        audit(conn,actor_id,hospital_id,'roster_import',{'rows':len(rows)})
    return len(rows)


def revoke_roster(actor_id,hospital_id,roster_id):
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        verified_team_actor(conn,actor_id,hospital_id)
        row=conn.execute('SELECT * FROM staff_roster WHERE id=? AND hospital_id=?',(roster_id,hospital_id)).fetchone()
        if not row: raise ValueError('Staff entry not found.')
        conn.execute('UPDATE staff_roster SET active=0,user_id=NULL WHERE id=?',(roster_id,))
        conn.execute('DELETE FROM staff_otps WHERE roster_id=?',(roster_id,))
        if row['user_id']:
            # Do not alter an account subsequently reassigned to another hospital or promoted.
            conn.execute("UPDATE users SET role='citizen',hospital_id=NULL WHERE id=? AND hospital_id=? AND role IN ('receptionist','bed_operator')",(row['user_id'],hospital_id))
            conn.execute('DELETE FROM sessions WHERE user_id=?',(row['user_id'],))
        audit(conn,actor_id,hospital_id,'roster_revoke',{'roster_id':roster_id,'previous_user_id':row['user_id']})


def mail_ready():
    return bool(config.SMTP_HOST and config.SMTP_FROM and config.SMTP_USERNAME and config.SMTP_PASSWORD)


def send_otp(email,code):
    if not mail_ready():
        raise ValueError('Email service is not configured. Ask the platform administrator to configure SMTP.')
    message=EmailMessage()
    message['Subject']='HealthScout staff verification code'
    message['From']=config.SMTP_FROM
    message['To']=email
    message.set_content(f'Your HealthScout staff verification code is {code}.\nIt expires in 10 minutes and can be used once.\nIf you did not request access, ignore this email. Do not share this code.')
    transport=smtplib.SMTP_SSL if config.SMTP_SSL else smtplib.SMTP
    try:
        kwargs={'timeout':10}
        if config.SMTP_SSL: kwargs['context']=ssl.create_default_context()
        with transport(config.SMTP_HOST,config.SMTP_PORT,**kwargs) as server:
            if not config.SMTP_SSL: server.starttls(context=ssl.create_default_context())
            server.login(config.SMTP_USERNAME,config.SMTP_PASSWORD)
            server.send_message(message)
    except (OSError,smtplib.SMTPException) as exc:
        raise ValueError('Verification email could not be sent. Try again later or contact the platform administrator.') from exc


def otp_digest(user_id,roster_id,code):
    return hmac.new(config.SECRET_KEY.encode(),f'staff:{user_id}:{roster_id}:{code}'.encode(),hashlib.sha256).hexdigest()


def eligible_user(conn,user_id):
    user=conn.execute('SELECT * FROM users WHERE id=? AND is_active=1',(user_id,)).fetchone()
    if not user or user['role']!='citizen' or user['hospital_id'] is not None:
        raise ValueError('Use an active citizen account without existing staff access.')
    if conn.execute("SELECT 1 FROM hospital_applications WHERE user_id=? AND status='pending'",(user_id,)).fetchone():
        raise ValueError('Resolve your pending application before joining through the staff roster.')


def request_otp(user_id,hospital_id,employee_id,email):
    if not mail_ready():
        raise ValueError('Email service is not configured. Ask the platform administrator to configure SMTP.')
    email=validate_email(email,required=True).lower()
    employee_id=employee_id.strip().upper()
    if not re.fullmatch(r'[A-Z0-9_-]{2,64}',employee_id):
        raise ValueError('Enter the employee ID provided by your hospital.')
    now=int(time.time()); code=f'{secrets.randbelow(1000000):06d}'
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        eligible_user(conn,user_id)
        row=conn.execute('''SELECT r.* FROM staff_roster r JOIN hospital_verifications v ON v.hospital_id=r.hospital_id
            WHERE r.hospital_id=? AND r.employee_id=? AND r.email=? AND r.active=1 AND r.user_id IS NULL''',
            (hospital_id,employee_id,email)).fetchone()
        if not row:
            raise ValueError('No eligible staff entry matches. Check your details with your hospital administrator.')
        recent=conn.execute('SELECT sent_at FROM staff_otp_requests WHERE (user_id=? OR roster_id=?) AND sent_at>?',
                            (user_id,row['id'],now-3600)).fetchall()
        if len(recent)>=5 or any(r['sent_at']>now-60 for r in recent):
            raise ValueError('Wait at least 60 seconds between codes. A maximum of 5 requests per hour is allowed.')
        conn.execute('DELETE FROM staff_otp_requests WHERE sent_at<?',(now-86400,))
        conn.execute('INSERT INTO staff_otp_requests(user_id,roster_id,sent_at) VALUES(?,?,?)',(user_id,row['id'],now))
        digest=otp_digest(user_id,row['id'],code)
        conn.execute('INSERT OR REPLACE INTO staff_otps(user_id,roster_id,digest,expires_at,attempts) VALUES(?,?,?,?,0)',
                     (user_id,row['id'],digest,now+600))
    try:
        send_otp(email,code)
    except ValueError:
        with db.get_connection() as conn:
            conn.execute('DELETE FROM staff_otps WHERE user_id=? AND digest=?',(user_id,digest))
        raise


def confirm_otp(user_id,code):
    failure=None
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        eligible_user(conn,user_id)
        row=conn.execute('''SELECT o.*,r.hospital_id,r.role,r.active,r.user_id AS claimed_by FROM staff_otps o
            JOIN staff_roster r ON r.id=o.roster_id WHERE o.user_id=?''',(user_id,)).fetchone()
        if not row or row['expires_at']<=int(time.time()) or row['attempts']>=5:
            failure='Code expired or unavailable. Request a new code.'
        elif not row['active'] or row['claimed_by'] is not None or not conn.execute('SELECT 1 FROM hospital_verifications WHERE hospital_id=?',(row['hospital_id'],)).fetchone():
            failure='Staff access is no longer available. Contact your hospital administrator.'
        elif not re.fullmatch(r'\d{6}',code) or not hmac.compare_digest(row['digest'],otp_digest(user_id,row['roster_id'],code)):
            conn.execute('UPDATE staff_otps SET attempts=attempts+1 WHERE user_id=?',(user_id,))
            failure='Incorrect code. You have at most 5 attempts before requesting another.'
        else:
            conn.execute('UPDATE users SET role=?,hospital_id=? WHERE id=?',(row['role'],row['hospital_id'],user_id))
            conn.execute('UPDATE staff_roster SET user_id=? WHERE id=?',(user_id,row['roster_id']))
            conn.execute('DELETE FROM staff_otps WHERE user_id=?',(user_id,))
            conn.execute('DELETE FROM sessions WHERE user_id=?',(user_id,))
            audit(conn,user_id,row['hospital_id'],'staff_email_verified',{'roster_id':row['roster_id'],'role':row['role']})
    # Raise after commit so failed attempts cannot roll back their counter.
    if failure: raise ValueError(failure)
