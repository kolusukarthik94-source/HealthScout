"""Regression checks for validation, private exports and honest notifications."""

import csv
import io
from datetime import datetime
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import pytest

from backend.app.services import booking_service
from backend.app.services.export_service import export_service
from backend.app.services.notification_service import notification_service


@pytest.fixture
def booking_inputs(monkeypatch):
    saved = []
    doctor = SimpleNamespace(id=1, available_days="Mon, Wed, Fri", consultation_fee=950.0)
    hospital = SimpleNamespace(id=1, doctors=[doctor])

    def save(**kwargs):
        saved.append(kwargs)
        return SimpleNamespace(id=42, **kwargs)

    fake_db = SimpleNamespace(
        get_hospital_by_id=lambda identifier: hospital if identifier == 1 else None,
        create_appointment=save,
    )
    monkeypatch.setattr(booking_service, "db", fake_db)
    monkeypatch.setattr(booking_service, "local_now", lambda: datetime(2026, 10, 25, 12, tzinfo=ZoneInfo("Asia/Kolkata")))
    data = dict(
        user_id=7, hospital_id=1, doctor_id=1,
        patient_name="Review Patient", patient_phone="9000000000",
        patient_email="review@example.invalid", appointment_date="2026-10-26",
        time_slot="10:00 AM - 11:00 AM", reason="Synthetic booking test",
    )
    return data, saved, doctor


@pytest.mark.parametrize("changes", [
    {"hospital_id": 2}, {"doctor_id": 99}, {"user_id": 0},
    {"appointment_date": "not-a-date"}, {"appointment_date": "2026-02-30"},
    {"appointment_date": "2026-10-24"}, {"appointment_date": "2026-10-27"},
    {"time_slot": "not-a-slot"}, {"patient_phone": "abcdefghij"},
    {"patient_phone": "9000000000123"}, {"patient_phone": "prefix9000000000"},
    {"patient_email": "invalid-address"}, {"patient_name": "A"}, {"reason": " "},
])
def test_invalid_booking_never_reaches_write(booking_inputs, changes):
    data, saved, _ = booking_inputs
    with pytest.raises((ValueError, LookupError)):
        booking_service.create_booking(**(data | changes))
    assert saved == []


def test_valid_booking_preserves_text_owner_and_agreed_fee(booking_inputs):
    data, saved, _ = booking_inputs
    result = booking_service.create_booking(**(data | {
        "patient_name": "  O'Connor-Singh  ",
        "patient_phone": "+91 90000 00000",
    }))
    assert result.patient_name == "O'Connor-Singh"
    assert result.patient_phone == "9000000000"
    assert saved[0]["user_id"] == 7
    assert saved[0]["consultation_fee"] == 950.0


def test_elapsed_same_day_slot_is_rejected(booking_inputs):
    data, saved, doctor = booking_inputs
    doctor.available_days = "All Days (24/7)"
    with pytest.raises(ValueError, match="already started"):
        booking_service.create_booking(**(data | {"appointment_date": "2026-10-25"}))
    assert not saved


@pytest.mark.parametrize("roster, expected", [
    ("Mon - Sat", {0, 1, 2, 3, 4, 5}),
    ("Mon, Wed, Fri", {0, 2, 4}),
    ("All Days (24/7)", set(range(7))),
    ("Fri - Mon", {4, 5, 6, 0}),
])
def test_seeded_doctor_rosters(roster, expected):
    assert booking_service.available_weekdays(roster) == expected


def test_unknown_roster_fails_closed():
    with pytest.raises(ValueError):
        booking_service.available_weekdays("Call the doctor")


def record(**changes):
    fields = dict(
        id=42, patient_name="Synthetic Patient", patient_phone="9000000000",
        patient_email="patient@example.invalid", appointment_date="2026-10-26",
        time_slot="10:00 AM - 11:00 AM", reason="Synthetic complaint",
        status="cancelled", consultation_fee=950.0, hospital_name="Test Hospital",
        doctor_name="Test Doctor", doctor_specialty="Cardiology", created_at="2026-10-25",
    )
    return SimpleNamespace(**(fields | changes))


def test_whatsapp_uses_current_status_recorded_fee_and_configured_origin():
    url = notification_service.generate_whatsapp_share_url(
        record(), "Test Hospital", "Test Doctor", "Cardiology", 500.0,
        base_url="https://health.example.invalid/", phone="9000000000",
    )
    query = parse_qs(urlparse(url).query)
    message = query["text"][0]
    assert query["phone"] == ["919000000000"]
    assert "CANCELLED" in message
    assert "₹950" in message and "₹500" not in message
    assert "https://health.example.invalid/appointments/42/slip" in message
    assert "authorized sign-in required" in message


def test_notification_simulation_does_not_claim_delivery_or_log_patient_data(monkeypatch):
    import backend.app.services.notification_service as module
    messages = []
    monkeypatch.setattr(module.logger, "info", lambda message, *args: messages.append(message % args if args else message))
    appointment = record()
    sms = notification_service.send_sms_confirmation(appointment, "Test Hospital", "Test Doctor", 500)
    whatsapp = notification_service.send_whatsapp_confirmation(appointment, "Test Hospital", "Test Doctor", "Cardiology", 500)
    for result in (sms, whatsapp):
        assert result["status"] == "SIMULATED"
        assert result["delivery_attempted"] is False
    log_text = " ".join(messages)
    for value in (appointment.patient_name, appointment.patient_phone, appointment.reason, appointment.patient_email):
        assert value not in log_text


def test_qr_is_status_aware_without_embedded_patient_details(monkeypatch):
    import qrcode
    captured = []
    original = qrcode.QRCode.add_data

    def capture(self, value, *args, **kwargs):
        captured.append(value)
        return original(self, value, *args, **kwargs)

    monkeypatch.setattr(qrcode.QRCode, "add_data", capture)
    result = export_service.generate_appointment_qr_base64(
        42, "Test Hospital", "Test Doctor", "Synthetic Patient", status="cancelled",
    )
    assert result.startswith("data:image/png;base64,")
    assert "STATUS: CANCELLED" in captured[0]
    assert "STATUS: CONFIRMED" not in captured[0]
    assert "Synthetic Patient" not in captured[0]
    assert "/appointments/42/slip" in captured[0]
    assert "sign-in required" in captured[0]


def test_csv_exports_only_explicit_records_and_neutralizes_formulas():
    exported = export_service.generate_appointments_csv([
        record(patient_name="=1+1", reason="  @SUM(1,2)"),
    ])
    rows = list(csv.reader(io.StringIO(exported)))
    assert len(rows) == 2
    assert rows[1][4] == "'=1+1"
    assert rows[1][9] == "'  @SUM(1,2)"
    assert len(list(csv.reader(io.StringIO(export_service.generate_appointments_csv([]))))) == 1
    with pytest.raises(TypeError):
        export_service.generate_appointments_csv()
