"""Doctor rosters and clock ranges shared by the booking UI and write transaction."""
import json
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from backend.config import config

TIME_SLOTS = {
    '10:00 AM - 11:00 AM': time(10), '12:00 PM - 01:00 PM': time(12),
    '03:00 PM - 04:00 PM': time(15), '06:00 PM - 07:00 PM': time(18),
}
DAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')


def local_now():
    return datetime.now(ZoneInfo(config.APP_TIMEZONE))


def available_weekdays(value):
    text = value.strip().lower().replace('–','-').replace('—','-')
    if text in {'all days','all days (24/7)','daily','24/7'}:
        return set(range(7))
    days = {name.lower():i for i,name in enumerate(DAYS)}
    result = set()
    for part in text.split(','):
        part = part.strip()
        match = re.fullmatch(r'(mon|tue|wed|thu|fri|sat|sun)\s*-\s*(mon|tue|wed|thu|fri|sat|sun)',part)
        if match:
            start,end = (days[d] for d in match.groups())
            while True:
                result.add(start)
                if start == end:
                    break
                start = (start+1)%7
        elif part in days:
            result.add(days[part])
        else:
            raise ValueError('Doctor availability is not configured for online booking')
    return result


def slot_bounds(label):
    try:
        start,end = label.split(' - ')
        a,b = (datetime.strptime(s, '%I:%M %p').time() for s in (start,end))
        if a >= b:
            raise ValueError()
        return a,b
    except (ValueError, AttributeError):
        raise ValueError('Choose a supported appointment time slot') from None


def slot_start(label):
    return slot_bounds(label)[0]


def make_schedule(days, start, end, minutes):
    try:
        days = sorted({int(d) for d in days})
        start = datetime.strptime(start, '%H:%M')
        end = datetime.strptime(end, '%H:%M')
        minutes = int(minutes)
    except (ValueError, TypeError):
        raise ValueError('Choose valid days and clinic hours.') from None
    if not days or min(days)<0 or max(days)>6 or minutes not in (15,20,30,45,60) or end<=start:
        raise ValueError('Choose working days, an end time after the start, and a supported slot length.')
    slots=[]
    while start+timedelta(minutes=minutes) <= end:
        finish = start+timedelta(minutes=minutes)
        slots.append(start.strftime('%I:%M %p')+' - '+finish.strftime('%I:%M %p'))
        start=finish
    if not slots or len(slots)>64:
        raise ValueError('Clinic hours must contain between 1 and 64 complete slots.')
    return json.dumps({'days':days,'slots':slots},sort_keys=True)


def offered_slots(doctor, day):
    if not doctor.get('is_active', True):
        return []
    if doctor.get('schedule_json'):
        roster=json.loads(doctor['schedule_json'])
        return roster['slots'] if day.weekday() in roster['days'] else []
    return list(TIME_SLOTS) if day.weekday() in available_weekdays(doctor['available_days']) else []


def check_slot(conn, doctor, day_text, label, now=None):
    now=now or local_now()
    try:
        day=date.fromisoformat(day_text)
    except (ValueError,TypeError):
        raise ValueError('Enter a valid appointment date.') from None
    if day<now.date():
        raise ValueError('Appointment date cannot be in the past')
    if label not in offered_slots(dict(doctor),day):
        raise ValueError('The selected doctor is not available at that time. Refresh the available slots.')
    if day==now.date() and slot_start(label)<=now.time().replace(tzinfo=None):
        raise ValueError('Choose a time slot that has not already started')
    if conn.execute('SELECT 1 FROM doctor_leave WHERE doctor_id=? AND day=?',(doctor['id'],day_text)).fetchone():
        raise ValueError('This doctor is on leave that day. Choose another date.')


def available_slots(doctor_id, day_text):
    from backend.app.models.database import db
    try:
        day=date.fromisoformat(day_text)
    except (ValueError,TypeError):
        raise ValueError('Enter a valid appointment date.') from None
    from backend.app.services.public_directory import visible_hospital
    db.expire_pending_appointments()
    with db.get_connection() as conn:
        doctor=conn.execute('SELECT * FROM doctors WHERE id=? AND is_active=1',(doctor_id,)).fetchone()
        if not doctor:
            raise LookupError('Doctor not found.')
        if not visible_hospital(db.get_hospital_by_id(doctor['hospital_id'])):
            raise LookupError('Hospital is not in the reviewed patient directory.')
        reserved={row[0] for row in conn.execute("SELECT time_slot FROM appointments WHERE doctor_id=? AND appointment_date=? AND status IN ('pending','confirmed')",(doctor_id,day_text))}
        slots=[]
        for label in offered_slots(dict(doctor),day):
            try:
                check_slot(conn,doctor,day_text,label)
            except ValueError:
                continue
            if label not in reserved:
                slots.append(label)
        return {'doctor_id':doctor_id,'date':day_text,'slots':slots,'timezone':config.APP_TIMEZONE}
