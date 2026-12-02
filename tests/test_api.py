"""Integration coverage for public discovery and authenticated booking flows."""

from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from backend.app.models.database import db
from backend.app.models.entities import AppointmentStatus
from backend.app.services.booking_service import local_now
from backend.app.services.notification_service import notification_service


def next_clinic_day():
    day = local_now().date() + timedelta(days=1)
    while day.weekday() not in {0, 2, 4}:
        day += timedelta(days=1)
    return day.isoformat()


def booking_data(**changes):
    return dict(
        hospital_id=1, doctor_id=1, patient_name="Synthetic Patient",
        patient_phone="9000000000", patient_email="synthetic@example.invalid",
        appointment_date=next_clinic_day(), time_slot="10:00 AM - 11:00 AM",
        reason="Synthetic checkup",
    ) | changes


def owned_booking(**changes):
    return db.create_appointment(
        **booking_data(**changes), user_id=db.get_user_by_username("patient1").id,
        consultation_fee=1000.0,
    )


def test_gateway_page(citizen_client):
    response = citizen_client.get("/")
    assert response.status_code == 200
    assert "HealthScout" in response.text
    from bs4 import BeautifulSoup
    page=BeautifulSoup(response.text,'html.parser')
    assert len(page.select('form[data-main-search]'))==1
    assert {a['href'] for a in page.select('.home-shortcut')} == {'/routine','/map','/my-bookings','/analytics'}
    assert page.select_one('.home-emergency-bar a[href="/emergency?locate=1"]')
    assert not page.select('.hero-metrics')


def test_emergency_page_rendering(client):
    response = client.get("/emergency?district=Hyderabad")
    assert response.status_code == 200
    from bs4 import BeautifulSoup
    page=BeautifulSoup(response.text,'html.parser')
    assert page.h1.get_text(strip=True) == 'Find nearby care.'
    assert page.select_one('#emergencyGpsButton')
    assert "Call Hospital" in response.text


def test_routine_page_filtering(client):
    response = client.get("/routine?specialty=Cardiology")
    assert response.status_code == 200
    assert "Routine Care" in response.text


def test_api_emergency_triage(client):
    response = client.get("/api/v1/emergency?lat=17.3850&lon=78.4867")
    assert response.status_code == 200
    data = response.json()
    assert data and "hospital" in data[0]
    assert "distance_km" in data[0]
    assert all(result["available_icu_beds"] > 0 for result in data)


def test_api_hospitals_list(client):
    response = client.get("/api/v1/hospitals")
    assert response.status_code == 200
    assert len(response.json()) >= 10


def test_api_analytics_kpis(client):
    response = client.get("/api/v1/analytics/kpis")
    assert response.status_code == 200
    assert "total_hospitals" in response.json()
    assert "available_icu_beds" in response.json()


def test_public_directory_exports(client):
    response = client.get("/api/v1/export/csv")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "Hospital ID,Name" in response.text
    response = client.get("/api/v1/export/excel")
    assert response.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in response.headers["content-type"]
    assert len(response.content) > 1000
    response = client.get("/api/v1/export/pdf")
    assert response.status_code == 200
    assert "application/pdf" in response.headers["content-type"]
    assert response.content.startswith(b"%PDF")


def test_unauthenticated_admin_redirect(client):
    response = client.get("/admin", follow_redirects=False)
    assert response.status_code == 303
    assert "/login" in response.headers["location"]


def test_citizen_registration_creates_usable_session_for_dotted_username(client):
    response = client.post("/register", data={
        "full_name": "Synthetic Citizen", "email": "citizen@example.invalid",
        "username": "citizen.test", "password": "SyntheticPassword123!",
    }, follow_redirects=False)
    assert response.status_code == 303
    assert "healthscout_session" in response.cookies
    assert client.get("/my-bookings", follow_redirects=False).status_code == 200
    assert client.get("/admin", follow_redirects=False).status_code == 403


def test_appointment_booking_flow(citizen_client):
    for changes in ({"patient_name": "A"}, {"patient_phone": "123"}):
        response = citizen_client.post("/appointments", data=booking_data(**changes), follow_redirects=False)
        assert response.status_code == 303
        assert "err=" in response.headers["location"]
    response = citizen_client.post("/appointments", data=booking_data(), follow_redirects=False)
    assert response.status_code == 303
    query = parse_qs(urlparse(response.headers["location"]).query)
    assert query["booked"] == ["1"]
    booking = db.get_appointment_by_id(int(query["app_id"][0]))
    assert booking.status == AppointmentStatus.PENDING
    assert booking.user_id == db.get_user_by_username("patient1").id
    assert booking.consultation_fee == 1000.0


def test_appointment_api_requires_valid_booking_and_preserves_owner(citizen_client):
    # Client-supplied ownership/status claims cannot override the authenticated
    # owner or the server's pending-confirmation policy.
    response = citizen_client.post("/api/v1/appointments", json=booking_data(
        user_id=db.get_user_by_username("admin").id, status="confirmed",
    ))
    assert response.status_code in {200, 201}
    assert response.json()["status"] == "pending"
    assert response.json()["user_id"] == db.get_user_by_username("patient1").id
    duplicate = citizen_client.post("/api/v1/appointments", json=booking_data())
    assert duplicate.status_code in {400, 409, 422}
    assert len(db.get_all_appointments()) == 1


@pytest.mark.parametrize("changes", [
    {"doctor_id": 4}, {"appointment_date": "not-a-date"},
    {"appointment_date": "2000-01-01"}, {"time_slot": "invalid"},
    {"patient_phone": "abcdefghij"}, {"hospital_id": 999999},
])
def test_invalid_api_booking_returns_client_error(citizen_client, changes):
    response = citizen_client.post("/api/v1/appointments", json=booking_data(**changes))
    assert 400 <= response.status_code < 500
    assert db.get_all_appointments() == []


def test_appointments_csv_requires_staff(client, citizen_client, admin_client):
    appointment = owned_booking()
    assert client.get("/api/v1/export/appointments/csv").status_code == 401
    assert citizen_client.get("/api/v1/export/appointments/csv").status_code == 403
    response = admin_client.get("/api/v1/export/appointments/csv")
    assert response.status_code == 200
    assert "Booking ID,Hospital Name" in response.text
    assert appointment.patient_name in response.text


def test_appointment_slip_qr_pass(citizen_client):
    appointment = owned_booking()
    response = citizen_client.get(f"/appointments/{appointment.id}/slip")
    assert response.status_code == 200
    assert "HealthScout Digital Pass" in response.text
    assert "data:image/png;base64," in response.text
    assert "INFORMATIONAL QR" in response.text
    assert "PENDING" in response.text
    assert f"#{appointment.id}" in response.text
    assert "no-store" in response.headers.get("cache-control", "")


def test_pwa_manifest_and_root_worker(client):
    response = client.get("/static/manifest.json")
    assert response.status_code == 200
    assert response.json()["name"] == "HealthScout - Regional Hospital & Bed Status Guide"
    assert response.json()["display"] == "standalone"
    response = client.get("/service-worker.js")
    assert response.status_code == 200
    assert "healthscout-cache" in response.text
    assert "/static/js/offline-status.js" in client.get("/").text
    assert "register('/service-worker.js'" in client.get("/static/js/offline-status.js").text


def test_illustrative_bed_projection_horizons():
    from backend.app.services.analyzer import analytics_engine
    result = analytics_engine.get_predictive_bed_forecast()
    assert "current_rate" in result
    assert "surge_status" in result
    assert [row["label"] for row in result["forecasts"]] == ["+2 Hours", "+4 Hours", "+6 Hours"]


def test_my_bookings_page_and_active_bar_api(citizen_client):
    appointment = owned_booking()
    response = citizen_client.get("/my-bookings")
    assert response.status_code == 200
    assert "My Bookings & QR Passes" in response.text
    assert f"TOKEN #{appointment.id}" in response.text
    assert "data:image/png;base64," in response.text
    response = citizen_client.get("/api/v1/appointments/latest")
    assert response.status_code == 200
    assert response.json()["id"] == appointment.id
    assert response.json()["active"] is True
    assert response.json()["status"] == "pending"
    assert "no-store" in response.headers.get("cache-control", "")


def test_whatsapp_confirmation_is_explicitly_simulated():
    appointment = owned_booking()
    result = notification_service.send_whatsapp_confirmation(
        appointment, "Synthetic Hospital", "Synthetic Doctor", "Cardiology", 1000.0,
    )
    assert result["status"] == "SIMULATED"
    assert result["delivery_attempted"] is False
    query = parse_qs(urlparse(result["direct_url"]).query)
    assert query["phone"] == ["919000000000"]
    assert "PENDING" in query["text"][0]
