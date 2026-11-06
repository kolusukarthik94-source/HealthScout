"""Shared appointment validation for HTML forms and JSON API requests."""

import re
from datetime import date, datetime, time
from typing import Optional
from zoneinfo import ZoneInfo

from backend.config import config
from backend.utils.contact_validation import validate_name, validate_email, normalize_phone
from backend.app.models.database import db
from backend.app.models.entities import Appointment


from backend.app.services.schedules import TIME_SLOTS, available_weekdays, local_now, offered_slots, slot_start


def _clean_text(value: str, label: str, minimum: int, maximum: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    value = value.strip()
    if not minimum <= len(value) <= maximum:
        raise ValueError(f"{label} must contain {minimum} to {maximum} characters")
    if any(ord(character) < 32 and character not in "\n\t" for character in value):
        raise ValueError(f"{label} contains invalid control characters")
    return value


def create_booking(
    *, user_id: int, hospital_id: int, doctor_id: int, patient_name: str,
    patient_phone: str, patient_email: Optional[str], appointment_date: str,
    time_slot: str, reason: str,
) -> Appointment:
    """Validate a request before the DB transaction reserves its active slot.

    The database enforces one pending/confirmed booking per doctor/date/slot,
    including concurrent requests. New records are pending hospital confirmation.
    Authorization and CSRF checks are the route's responsibility.
    """
    for label, identifier in (("User", user_id), ("Hospital", hospital_id), ("Doctor", doctor_id)):
        if not isinstance(identifier, int) or isinstance(identifier, bool) or identifier <= 0:
            raise ValueError(f"{label} ID must be a positive integer")

    patient_name = validate_name(patient_name, "Patient name", maximum=100)
    patient_phone = normalize_phone(patient_phone)
    reason = _clean_text(reason, "Reason for visit", 1, 500)
    patient_email = validate_email(patient_email, required=False)

    if not isinstance(appointment_date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", appointment_date):
        raise ValueError("Appointment date must use YYYY-MM-DD")
    try:
        day = date.fromisoformat(appointment_date)
    except ValueError as exc:
        raise ValueError("Enter a valid appointment date") from exc
    now = local_now()
    if day < now.date():
        raise ValueError("Appointment date cannot be in the past")
    if day == now.date() and slot_start(time_slot) <= now.time().replace(tzinfo=None):
        raise ValueError("Choose a time slot that has not already started")

    hospital = db.get_hospital_by_id(hospital_id)
    from backend.app.services.public_directory import visible_hospital
    if hospital is None or not visible_hospital(hospital):
        raise LookupError("Hospital not found")
    doctor = next((doctor for doctor in hospital.doctors if doctor.id == doctor_id), None)
    if doctor is None:
        raise ValueError("The selected doctor does not belong to this hospital")
    if day.weekday() not in available_weekdays(doctor.available_days):
        raise ValueError("The selected doctor is not available on that weekday")

    if time_slot not in offered_slots(vars(doctor), day):
        raise ValueError("Choose a supported appointment time slot")

    # Store original text, not HTML entities. Templates/JSON serializers perform
    # contextual output encoding; persistence must remain presentation-neutral.
    return db.create_appointment(
        user_id=user_id, hospital_id=hospital_id, doctor_id=doctor_id,
        patient_name=patient_name, patient_phone=patient_phone,
        patient_email=patient_email, appointment_date=day.isoformat(),
        time_slot=time_slot, reason=reason,
        consultation_fee=doctor.consultation_fee,
    )
