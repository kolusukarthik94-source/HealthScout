"""Cross-user privacy, administrator scope and session revocation regressions."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.config import config
from backend.app.models.database import db
from tests.dates import future_monday
from backend.app.models.entities import UserRole
from backend.app.services.booking_service import local_now
from backend.utils.security import SecurityManager


def make_booking(*, user_id=None, hospital_id=1, doctor_id=1, name="Owner Only Patient", slot="10:00 AM - 11:00 AM"):
    return db.create_appointment(
        user_id=user_id or db.get_user_by_username("patient1").id,
        hospital_id=hospital_id, doctor_id=doctor_id, patient_name=name,
        patient_phone="9000000000", patient_email="private@example.invalid",
        appointment_date=future_monday(),
        time_slot=slot, reason="PRIVATE_SYNTHETIC_COMPLAINT", consultation_fee=None,
    )


def new_client(username, *, role=UserRole.CITIZEN, hospital_id=None):
    user = db.create_user(
        username=username, email=f"{username}@example.invalid",
        password="SyntheticPassword123!", full_name="Synthetic Account",
        role=role, hospital_id=hospital_id,
    )
    client = TestClient(app)
    response = client.post("/login", data={"username": username, "password": "SyntheticPassword123!"}, follow_redirects=False)
    assert response.status_code == 303
    return client, user


@pytest.mark.parametrize("path, payload", [
    ("/api/v1/hospitals/1/beds", {"available_icu_beds": 1, "available_general_beds": 1}),
    ("/api/v1/scrape/trigger", None),
])
def test_anonymous_and_citizen_cannot_mutate_hospital_data(client, citizen_client, path, payload):
    before = db.get_hospital_by_id(1).bed_status
    assert client.post(path, json=payload).status_code == 401
    assert citizen_client.post(path, json=payload).status_code == 403
    after = db.get_hospital_by_id(1).bed_status
    assert after.available_icu_beds == before.available_icu_beds
    assert after.available_general_beds == before.available_general_beds
    assert db.get_recent_scrape_logs() == []


def test_citizen_cannot_use_admin_html_routes(citizen_client):
    assert citizen_client.get("/admin", follow_redirects=False).status_code == 403
    assert citizen_client.post("/admin/update-beds", data={"hospital_id": 1, "available_icu": 1, "available_general": 1}, follow_redirects=False).status_code == 403
    assert citizen_client.post("/admin/trigger-scrape", follow_redirects=False).status_code == 403
    assert citizen_client.get("/settings/backup-json").status_code == 403


def test_anonymous_visitors_cannot_read_or_cancel_patient_records(client):
    appointment = make_booking()
    for path in (f"/appointments/{appointment.id}/slip", f"/hospitals/1?booked=1&app_id={appointment.id}"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code in {303, 401, 404}
        assert appointment.patient_name not in response.text
    assert client.get("/my-bookings", follow_redirects=False).status_code == 303
    assert client.get("/api/v1/appointments/latest").status_code == 401
    assert client.get("/api/v1/export/appointments/csv").status_code == 401
    assert client.post(f"/appointments/{appointment.id}/cancel", follow_redirects=False).status_code in {303, 401, 404}
    assert db.get_appointment_by_id(appointment.id).status.value == "pending"


def test_same_phone_does_not_grant_cross_user_access(citizen_client):
    owner_booking = make_booking()
    stranger, user = new_client("other.citizen")
    other_booking = make_booking(user_id=user.id, name="Other Account Patient", slot="12:00 PM - 01:00 PM")
    for path in (f"/appointments/{owner_booking.id}/slip", f"/hospitals/1?booked=1&app_id={owner_booking.id}"):
        assert stranger.get(path, follow_redirects=False).status_code == 404
    assert stranger.post(f"/appointments/{owner_booking.id}/cancel", follow_redirects=False).status_code == 404
    listing = stranger.get("/my-bookings?phone=9000000000")
    assert listing.status_code == 200
    assert owner_booking.patient_name not in listing.text
    assert other_booking.patient_name in listing.text
    latest = stranger.get("/api/v1/appointments/latest").json()
    assert latest["id"] == other_booking.id
    owner_listing = citizen_client.get("/my-bookings")
    assert owner_booking.patient_name in owner_listing.text
    assert other_booking.patient_name not in owner_listing.text
    assert db.get_appointment_by_id(owner_booking.id).status.value == "pending"


def test_editable_last_booking_cookie_cannot_select_another_patient():
    appointment = make_booking()
    stranger, _ = new_client("stranger")
    stranger.cookies.set("hs_last_appointment_id", str(appointment.id))
    response = stranger.get("/api/v1/appointments/latest")
    assert response.status_code == 200
    assert response.json()["active"] is False
    assert appointment.patient_name not in response.text


def test_owner_cannot_render_booking_under_different_hospital(citizen_client):
    appointment = make_booking()
    assert citizen_client.get(f"/hospitals/2?booked=1&app_id={appointment.id}").status_code == 404
    assert citizen_client.get(f"/hospitals/1?booked=1&app_id={appointment.id}").status_code == 200


def test_owner_can_cancel_and_no_cancelled_booking_is_active(citizen_client):
    appointment = make_booking()
    response = citizen_client.post(f"/appointments/{appointment.id}/cancel", follow_redirects=False)
    assert response.status_code == 303
    assert db.get_appointment_by_id(appointment.id).status.value == "cancelled"
    assert citizen_client.get("/api/v1/appointments/latest").json()["active"] is False
    assert "CANCELLED" in citizen_client.get(f"/appointments/{appointment.id}/slip").text


def test_only_authorized_staff_can_confirm_a_booking(citizen_client, admin_client):
    appointment = make_booking()
    path = f"/admin/appointments/{appointment.id}/status"
    assert citizen_client.post(path, data={"status": "confirmed"}, follow_redirects=False).status_code == 403
    assert db.get_appointment_by_id(appointment.id).status.value == "pending"
    assert admin_client.post(path, data={"status": "confirmed"}, follow_redirects=False).status_code == 303
    assert db.get_appointment_by_id(appointment.id).status.value == "confirmed"


def test_hospital_administrator_is_limited_to_assigned_hospital():
    first = make_booking()
    second = make_booking(hospital_id=2, doctor_id=4, name="Hospital Two Patient")
    staff, _ = new_client("hospital.staff", role=UserRole.HOSPITAL_ADMIN, hospital_id=2)
    payload = {"available_icu_beds": 3, "available_general_beds": 4}
    assert staff.post("/api/v1/hospitals/1/beds", json=payload).status_code == 403
    assert staff.post("/api/v1/hospitals/2/beds", json=payload).status_code == 200
    assert staff.post("/admin/update-beds", data={"hospital_id": 1, "available_icu": 1, "available_general": 1}, follow_redirects=False).status_code == 403
    assert staff.get(f"/appointments/{first.id}/slip").status_code == 404
    assert staff.get(f"/appointments/{second.id}/slip").status_code == 200
    assert staff.post(f"/appointments/{first.id}/cancel", follow_redirects=False).status_code == 404
    assert staff.post(f"/admin/appointments/{first.id}/status", data={"status": "confirmed"}, follow_redirects=False).status_code == 404
    dashboard = staff.get("/admin?tab=appointments")
    assert dashboard.status_code == 200
    assert first.patient_name not in dashboard.text
    assert second.patient_name in dashboard.text
    exported = staff.get("/api/v1/export/appointments/csv")
    assert exported.status_code == 200
    assert first.patient_name not in exported.text
    assert second.patient_name in exported.text
    assert staff.post("/api/v1/scrape/trigger").status_code == 403
    assert staff.get("/settings/backup-json").status_code == 403


def test_unassigned_hospital_administrator_has_no_staff_access():
    staff, _ = new_client("unassigned.staff", role=UserRole.HOSPITAL_ADMIN)
    assert staff.get("/admin", follow_redirects=False).status_code == 403
    assert staff.get("/api/v1/export/appointments/csv").status_code == 403


def test_role_change_takes_effect_for_existing_session(admin_client):
    user = db.get_user_by_username("admin")
    assert admin_client.get("/admin").status_code == 200
    with db.get_connection() as conn:
        conn.execute("UPDATE users SET role='citizen' WHERE id=?", (user.id,))
    assert admin_client.get("/admin", follow_redirects=False).status_code == 403
    assert admin_client.post("/api/v1/hospitals/1/beds", json={"available_icu_beds": 1, "available_general_beds": 1}).status_code == 403


def test_logout_revokes_session_and_get_does_not_log_out(citizen_client):
    token = citizen_client.cookies.get(config.SESSION_COOKIE_NAME)
    assert citizen_client.get("/my-bookings").status_code == 200
    citizen_client.get("/logout", follow_redirects=False)
    assert citizen_client.get("/my-bookings", follow_redirects=False).status_code == 200
    response = citizen_client.post("/logout", follow_redirects=False)
    assert response.status_code == 303
    assert citizen_client.get("/api/v1/appointments/latest").status_code == 401
    replay = TestClient(app)
    replay.cookies.set(config.SESSION_COOKIE_NAME, token)
    assert replay.get("/api/v1/appointments/latest").status_code == 401


def test_forged_or_unregistered_signed_cookie_is_rejected(client):
    client.cookies.set(config.SESSION_COOKIE_NAME, "1.fake.superadmin.admin.signature")
    assert client.get("/api/v1/appointments/latest").status_code == 401
    admin = db.get_user_by_username("admin")
    # A valid signature alone is insufficient: server-side session registration
    # is mandatory, so old signed cookies cannot bypass revocation.
    signed = SecurityManager.create_session_token(admin.id, admin.username, "superadmin")
    client.cookies.set(config.SESSION_COOKIE_NAME, signed)
    assert client.get("/api/v1/appointments/latest").status_code == 401


def test_cross_origin_mutations_are_rejected(citizen_client, admin_client):
    appointment = make_booking()
    response = citizen_client.post(f"/appointments/{appointment.id}/cancel", headers={"Origin": "https://attacker.invalid"}, follow_redirects=False)
    assert response.status_code == 403
    assert db.get_appointment_by_id(appointment.id).status.value == "pending"
    response = admin_client.post("/api/v1/hospitals/1/beds", json={"available_icu_beds": 1, "available_general_beds": 1}, headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403
