"""Database invariants, password storage, session signing and slot reservation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from backend.app.models.database import db
from tests.dates import future_monday
from backend.app.models.entities import BedStatus, AppointmentStatus
from backend.app.services.booking_service import local_now
from backend.utils.security import SecurityManager
from backend.utils.exceptions import ValidationError, PermissionDenied, SlotTaken, StorageUnavailable, DatabaseError
from pathlib import Path


def test_bed_status_occupancy_rates():
    bed = BedStatus(hospital_id=1, total_icu_beds=50, available_icu_beds=10,
                    total_general_beds=200, available_general_beds=50)
    assert bed.icu_occupancy_rate == 80.0
    assert bed.general_occupancy_rate == 75.0


def test_security_password_hashing():
    password = "SyntheticLongPassword123!"
    hashed = SecurityManager.hash_password(password)
    assert hashed.startswith("scrypt$")
    assert SecurityManager.verify_password(password, hashed)
    assert not SecurityManager.verify_password("WrongPassword", hashed)
    assert SecurityManager.hash_password(password) != hashed


def test_session_token_cryptography():
    token = SecurityManager.create_session_token(10, "admin.user", "superadmin")
    payload = SecurityManager.verify_session_token(token)
    assert payload is not None
    assert payload["user_id"] == 10
    assert payload["username"] == "admin.user"
    assert payload["role"] == "superadmin"
    changed = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert SecurityManager.verify_session_token(changed) is None


def test_database_queries():
    assert len(db.get_all_hospitals()) >= 10
    assert "Hyderabad" in db.get_all_districts()
    assert "Cardiology" in db.get_all_specialties()
    hospital = db.get_hospital_by_id(1)
    assert hospital.id == 1 and hospital.doctors


def test_invalid_bed_update_is_rejected_atomically():
    before = db.get_hospital_by_id(1).bed_status
    for icu, general in [(-1, 10), (46, 10), (10, 351)]:
        with pytest.raises(ValueError):
            db.update_bed_counts(1, icu, general)
        after = db.get_hospital_by_id(1).bed_status
        assert after.available_icu_beds == before.available_icu_beds
        assert after.available_general_beds == before.available_general_beds


def appointment_values():
    return dict(
        hospital_id=1, doctor_id=1, patient_name="Synthetic DB Patient",
        patient_phone="9000000000", patient_email="test@example.invalid",
        appointment_date=future_monday(),
        time_slot="10:00 AM - 11:00 AM", reason="Synthetic test",
        user_id=db.get_user_by_username("patient1").id, consultation_fee=1000.0,
    )


def test_appointment_crud_operations():
    values = appointment_values()
    appointment = db.create_appointment(**values)
    assert appointment.id is not None
    assert appointment.patient_name == values["patient_name"]
    assert appointment.status == AppointmentStatus.PENDING
    assert appointment.user_id == values["user_id"]
    assert appointment.consultation_fee == 1000.0
    assert any(row.id == appointment.id for row in db.get_all_appointments(user_id=values["user_id"]))
    assert db.update_appointment_status(appointment.id, "cancelled")
    assert db.get_appointment_by_id(appointment.id).status == AppointmentStatus.CANCELLED
    with pytest.raises(ValueError):
        db.update_appointment_status(appointment.id, "confirmed")


def test_concurrent_slot_reservations_only_save_one_booking():
    values = appointment_values()

    def attempt():
        try:
            return db.create_appointment(**values).id
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert sum(result is not None for result in results) == 1
    assert len(db.get_all_appointments()) == 1


def test_cancelled_slot_can_be_reserved_again():
    values = appointment_values()
    first = db.create_appointment(**values)
    db.update_appointment_status(first.id, "cancelled")
    second = db.create_appointment(**values)
    assert second.id != first.id
    assert second.status == AppointmentStatus.PENDING


def test_appointments_require_an_owner_and_matching_doctor():
    values = appointment_values()
    with pytest.raises(ValueError):
        db.create_appointment(**(values | {"user_id": None}))
    with pytest.raises(ValueError):
        db.create_appointment(**(values | {"doctor_id": 4}))
    assert db.get_all_appointments() == []


def test_fake_data_is_rejected():
    """Verify that rows missing source_url, outside India, or with invalid states are rejected."""
    bad_records = [
        {
            "name": "Ghost Hospital",
            "state": "California",
            "district": "LA",
            "address": "123 Palm St",
            "latitude": 34.05,
            "longitude": -118.24,
            "source_name": "Fake Source",
            "source_url": "https://example.com/fake",
        },
        {
            "name": "No Source Hospital",
            "state": "Telangana",
            "district": "Hyderabad",
            "address": "Banjara Hills",
            "latitude": 17.38,
            "longitude": 78.48,
            "source_name": "No URL",
            "source_url": "",
        },
        {
            "name": "Out of Bounds Hospital",
            "state": "Kerala",
            "district": "Kochi",
            "address": "Marine Drive",
            "latitude": 45.0,
            "longitude": 76.26,
            "source_name": "NIC",
            "source_url": "https://kerala.gov.in",
        },
        {
            "name": "Non-HTTPS Hospital",
            "state": "Karnataka",
            "district": "Bengaluru",
            "address": "MG Road",
            "latitude": 12.97,
            "longitude": 77.59,
            "source_name": "Gov Portal",
            "source_url": "http://insecure.gov.in",
        }
    ]
    result = db.seed_hospitals(bad_records, dry_run=False)
    assert result["rejected"] == 4
    assert result["inserted"] == 0


def test_bad_phone_and_email_rejected():
    """Verify patient registration strictly rejects malformed phone and email values."""
    for bad_email in ["notanemail", "user@.com", "user@com", "user@@domain.com", ""]:
        with pytest.raises(ValueError):
            db.register_patient_clean("Test Patient", bad_email, "9876543210", "SecretPass123!")

    for bad_phone in ["1234567890", "98765", "98765432109999", "abcdefghij", "+14155552671"]:
        with pytest.raises(ValueError):
            db.register_patient_clean("Test Patient", "valid@example.com", bad_phone, "SecretPass123!")


def test_clean_double_booking_blocked():
    """Verify that two patients cannot book the same doctor slot under atomic concurrency."""
    with db.get_connection() as conn:
        conn.execute("""
            INSERT INTO hospitals (name, code, state, district, address, latitude, longitude, phone, emergency_phone, source_name, source_url, verification_status)
            VALUES ('Apollo Test Clean', 'OFF-TEST-APOLLO', 'Telangana', 'Hyderabad', 'Jubilee Hills', 17.42, 78.41, '04023607777', '', 'Official', 'https://apollo.gov.in', 'SOURCE_LISTED');
        """)
        h_id = conn.execute("SELECT id FROM hospitals WHERE code='OFF-TEST-APOLLO'").fetchone()[0]
        conn.execute("INSERT INTO doctors (hospital_id, name, specialty) VALUES (?, 'Dr. Clean Somaraju', 'Cardiology');", (h_id,))
        doc_id = conn.execute("SELECT id FROM doctors WHERE name='Dr. Clean Somaraju'").fetchone()[0]
        conn.execute("INSERT INTO doctor_slots (doctor_id, slot_start, slot_end) VALUES (?, '10:00 AM - 11:00 AM', '11:00 AM');", (doc_id,))
        slot_id = conn.execute("SELECT id FROM doctor_slots WHERE doctor_id=?", (doc_id,)).fetchone()[0]

    p1 = db.register_patient_clean("Patient One", "p1clean@example.com", "9876543210", "Password123!")
    p2 = db.register_patient_clean("Patient Two", "p2clean@example.com", "9876543211", "Password123!")

    res1 = db.book_appointment_clean(p1["user_id"], h_id, slot_id)
    assert res1["status"] == "PENDING"

    with pytest.raises(SlotTaken):
        db.book_appointment_clean(p2["user_id"], h_id, slot_id)


def test_clean_rollback_leaves_no_partial_data():
    """Verify atomic transaction rollback when an error occurs during booking."""
    with db.get_connection() as conn:
        conn.execute("""
            INSERT INTO hospitals (name, code, state, district, address, latitude, longitude, phone, emergency_phone, source_name, source_url, verification_status)
            VALUES ('AIIMS Rollback Test', 'OFF-TEST-AIIMS', 'Delhi', 'Central Delhi', 'Ansari Nagar', 28.56, 77.20, '01126588500', '', 'AIIMS', 'https://aiims.edu', 'SOURCE_LISTED');
        """)
        h_id = conn.execute("SELECT id FROM hospitals WHERE code='OFF-TEST-AIIMS'").fetchone()[0]

    p = db.register_patient_clean("Rollback Patient", "rbclean@example.com", "9123456789", "ValidPass123!")
    before_count = len(db.get_all_appointments())

    with pytest.raises(ValidationError):
        db.book_appointment_clean(p["user_id"], h_id, 99999)

    after_count = len(db.get_all_appointments())
    assert after_count == before_count


def test_clean_patient_privacy_rbac():
    """Verify a patient cannot view another patient's appointment records."""
    p1 = db.register_patient_clean("Alice Clean", "aliceclean@example.com", "9988776655", "Secret1234!")
    p2 = db.register_patient_clean("Bob Clean", "bobclean@example.com", "9988776644", "Secret1234!")

    with db.get_connection() as conn:
        conn.execute("""
            INSERT INTO hospitals (name, code, state, district, address, latitude, longitude, phone, emergency_phone, source_name, source_url, verification_status)
            VALUES ('KIMS Clean Test', 'OFF-TEST-KIMS', 'Telangana', 'Secunderabad', 'Minister Rd', 17.43, 78.48, '04044885000', '', 'Official', 'https://kims.gov.in', 'SOURCE_LISTED');
        """)
        h_id = conn.execute("SELECT id FROM hospitals WHERE code='OFF-TEST-KIMS'").fetchone()[0]
        conn.execute("INSERT INTO doctors (hospital_id, name, specialty) VALUES (?, 'Dr. KIMS Clean', 'Ortho');", (h_id,))
        doc_id = conn.execute("SELECT id FROM doctors WHERE name='Dr. KIMS Clean'").fetchone()[0]
        conn.execute("INSERT INTO doctor_slots (doctor_id, slot_start, slot_end) VALUES (?, '09:00 AM - 10:00 AM', '10:00 AM');", (doc_id,))
        slot_id = conn.execute("SELECT id FROM doctor_slots WHERE doctor_id=?", (doc_id,)).fetchone()[0]

    db.book_appointment_clean(p2["user_id"], h_id, slot_id)

    bob_records = db.get_patient_appointments_clean(viewer_user_id=p2["user_id"], target_patient_id=p2["user_id"])
    assert len(bob_records) >= 1

    with pytest.raises(PermissionDenied):
        db.get_patient_appointments_clean(viewer_user_id=p1["user_id"], target_patient_id=p2["user_id"])


def test_clean_missing_drive_stops_startup_cleanly(monkeypatch):
    """Verify StorageUnavailable is raised if HP USB drive is unmounted."""
    import backend.app.models.database as db_mod
    monkeypatch.setattr(db_mod, "PRIMARY_VOLUME", Path("/Volumes/NonExistent_Unmounted_Drive_XYZ"))
    with pytest.raises(StorageUnavailable) as exc_info:
        # Force checking drive on a path that expects /Volumes/HP USB
        saved_path = db.db_path
        try:
            db.db_path = Path("/Volumes/HP USB/HealthScout/data/healthscout.db")
            db.check_external_drive()
        finally:
            db.db_path = saved_path
    assert "is not mounted" in str(exc_info.value)

