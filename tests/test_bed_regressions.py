"""Regressions for accurate emergency matches and conservative data extraction."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from backend.app.models.entities import BedStatus, Hospital
from backend.app.services import haversine as geo
from backend.app.services import scraper as scraper_module
from backend.app.services.scraper import HospitalScraper, ScrapeTarget
from backend.utils.exceptions import ScrapingError
from backend.utils.regex_patterns import RegExCleaner


def hospital(**bed_overrides):
    bed = {
        "hospital_id": 1,
        "total_icu_beds": 20,
        "available_icu_beds": 5,
        "total_general_beds": 40,
        "available_general_beds": 10,
        "oxygen_available": True,
        "ventilator_available": True,
        "data_source": "staff",
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
    bed.update(bed_overrides)
    return Hospital(
        id=1, name="Synthetic Hospital", code="SYNTHETIC", address="Test address",
        district="Hyderabad", latitude=17.4, longitude=78.4,
        phone="04012345678", emergency_phone="04012345678", bed_status=BedStatus(**bed),
    )


@pytest.mark.parametrize("equipment", ["oxygen", "ventilator"])
def test_missing_required_equipment_never_falls_back(monkeypatch, equipment):
    h = hospital(**{f"{equipment}_available": False})
    monkeypatch.setattr(geo.db, "get_all_hospitals", lambda: [h])
    results = geo.emergency_triage(**{f"{equipment}_only": True})
    assert results == []


def test_full_icu_never_returns_as_available(monkeypatch):
    monkeypatch.setattr(geo.db, "get_all_hospitals", lambda: [hospital(available_icu_beds=0)])
    assert geo.emergency_triage() == []


def test_stale_bed_observation_is_excluded(monkeypatch):
    old = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    monkeypatch.setattr(geo.db, "get_all_hospitals", lambda: [hospital(last_updated=old)])
    assert geo.emergency_triage() == []


@pytest.mark.parametrize("source", ["demo", "unknown"])
def test_production_excludes_unverified_sources(monkeypatch, source):
    monkeypatch.setattr(geo, "config", SimpleNamespace(
        DEMO_MODE=False, DEFAULT_DISTRICT="Hyderabad", DEFAULT_LATITUDE=17.385,
        DEFAULT_LONGITUDE=78.4867,
    ))
    monkeypatch.setattr(geo.db, "get_all_hospitals", lambda: [hospital(data_source=source)])
    assert geo.emergency_triage() == []


def test_fresh_matching_hospital_remains_available(monkeypatch):
    monkeypatch.setattr(geo.db, "get_all_hospitals", lambda: [hospital()])
    results = geo.emergency_triage(oxygen_only=True, ventilator_only=True)
    assert len(results) == 1
    assert results[0].available_icu_beds == 5


@pytest.fixture
def isolated_scraper(monkeypatch):
    service = HospitalScraper()
    calls = []
    logs = []
    monkeypatch.setattr(scraper_module, "config", SimpleNamespace(DEMO_MODE=True))
    monkeypatch.setattr(scraper_module.db, "update_bed_counts", lambda **kwargs: calls.append(kwargs) or True)
    monkeypatch.setattr(scraper_module.db, "log_scrape_action", lambda **kwargs: logs.append(kwargs))
    return service, calls, logs


def test_explicit_zero_counts_are_saved(isolated_scraper, monkeypatch):
    service, calls, logs = isolated_scraper
    monkeypatch.setattr(service, "fetch_source_html", lambda target: "ICU: 0 beds. General Ward: 0 beds.")
    result = service.scrape_single_target(ScrapeTarget(1, "Synthetic Hospital", "fixture.html", True))
    assert result["status"] == "SUCCESS"
    assert calls == [{"hospital_id": 1, "available_icu": 0, "available_general": 0, "data_source": "demo"}]
    assert logs[0]["status"] == "SUCCESS"


def test_missing_fields_do_not_overwrite_counts(isolated_scraper, monkeypatch):
    service, calls, logs = isolated_scraper
    monkeypatch.setattr(service, "fetch_source_html", lambda target: "No availability data in this page.")
    result = service.scrape_single_target(ScrapeTarget(1, "Synthetic Hospital", "fixture.html", True))
    assert result["status"] == "FAILED"
    assert calls == []
    assert logs[0]["status"] == "FAILED"


def test_partial_extraction_preserves_unknown_field(isolated_scraper, monkeypatch):
    service, calls, _ = isolated_scraper
    monkeypatch.setattr(service, "fetch_source_html", lambda target: "Available ICU beds: 0.")
    result = service.scrape_single_target(ScrapeTarget(1, "Synthetic Hospital", "fixture.html", True))
    assert result["status"] == "PARTIAL"
    assert calls[0]["available_icu"] == 0
    assert calls[0]["available_general"] is None


def test_missing_hospital_is_failed_scrape(isolated_scraper, monkeypatch):
    service, _, _ = isolated_scraper
    monkeypatch.setattr(service, "fetch_source_html", lambda target: "ICU: 2 beds. General: 4 beds.")
    monkeypatch.setattr(scraper_module.db, "update_bed_counts", lambda **kwargs: False)
    result = service.scrape_single_target(ScrapeTarget(99999, "Unknown Hospital", "fixture.html", True))
    assert result["status"] == "FAILED"


def test_production_disables_default_and_explicit_mock_targets(isolated_scraper, monkeypatch):
    service, calls, _ = isolated_scraper
    monkeypatch.setattr(scraper_module, "config", SimpleNamespace(DEMO_MODE=False))
    with pytest.raises(ScrapingError, match="production scraping targets"):
        service.run_concurrent_scraping()
    result = service.scrape_single_target(ScrapeTarget(1, "Synthetic Hospital", "fixture.html", True))
    assert result["status"] == "FAILED"
    assert calls == []


def test_parser_distinguishes_zero_missing_and_total_capacity():
    assert RegExCleaner.extract_bed_counts("ICU: 0. General: 0.") == (0, 0)
    assert RegExCleaner.extract_bed_counts("Available ICU beds: 8.") == (8, None)
    assert RegExCleaner.extract_bed_counts("No bed information.") == (None, None)
    assert RegExCleaner.extract_bed_counts("Total ICU beds: 45. General available: 0") == (None, 0)
    assert RegExCleaner.extract_bed_counts("Emergency Hotline: 040-12345678") == (None, None)
    assert RegExCleaner.extract_bed_counts("ICU: 45 total. General beds: 30 occupied.") == (None, None)
    assert RegExCleaner.extract_bed_counts("ICU2026 census. Ward7 directory") == (None, None)
    assert RegExCleaner.extract_bed_counts("ICU unavailable. General available: 5") == (None, 5)
    assert RegExCleaner.extract_bed_counts("ICU: -1. General: 2.5") == (None, None)


@pytest.mark.parametrize("text, expected", [
    ("Fee: 1000", 1000.0), ("Rs. 1200", 1200.0), ("Rs. 1,200", 1200.0),
    ("500 INR", 500.0), ("₹ 10000", 10000.0),
])
def test_fee_parser_consumes_whole_amount(text, expected):
    assert RegExCleaner.extract_fee(text) == expected


def test_landline_retains_area_code_and_mobile_rejects_extra_digits():
    assert RegExCleaner.extract_phone("Call 040-23607777") == "04023607777"
    assert RegExCleaner.extract_phone("Call (040) 2360-7777") == "04023607777"
    assert RegExCleaner.extract_phone("Call 08645-280000") == "08645280000"
    assert RegExCleaner.extract_phone("Call +91 98765 43210") == "9876543210"
    assert RegExCleaner.extract_phone("987654321012345") is None


def test_rating_parser_does_not_pick_a_bed_count():
    assert RegExCleaner.extract_rating("ICU: 15 beds. Rating: 4.8 / 5") == 4.8
    assert RegExCleaner.extract_rating("ICU: 15 beds") is None


def test_partial_database_update_preserves_untouched_count_and_old_timestamp():
    from backend.app.models.database import db

    old_time = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    before = db.get_hospital_by_id(1).bed_status
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET last_updated=? WHERE hospital_id=1", (old_time,))
    assert db.update_bed_counts(1, available_icu=0, data_source=before.data_source)
    after = db.get_hospital_by_id(1).bed_status
    assert after.available_icu_beds == 0
    assert after.available_general_beds == before.available_general_beds
    assert after.last_updated == old_time
    assert not after.is_fresh


def test_full_database_snapshot_updates_zero_counts():
    from backend.app.models.database import db

    assert db.update_bed_counts(1, available_icu=0, available_general=0, data_source="staff")
    after = db.get_hospital_by_id(1).bed_status
    assert after.available_icu_beds == after.available_general_beds == 0
    assert after.data_source == "demo"  # Sample hospitals never become verified by an edit.
    assert after.is_fresh


def test_database_rejects_over_capacity_without_mutating_record():
    from backend.app.models.database import db

    before = db.get_hospital_by_id(1).bed_status
    with pytest.raises(ValueError):
        db.update_bed_counts(1, available_icu=before.total_icu_beds + 1, available_general=0)
    after = db.get_hospital_by_id(1).bed_status
    assert after.available_icu_beds == before.available_icu_beds
    assert after.available_general_beds == before.available_general_beds


def test_concurrent_capacity_and_availability_changes_are_atomic():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from backend.app.models.database import db

    assert db.update_bed_counts(1, available_icu=5, available_general=5, total_icu=10, total_general=10)
    start = Barrier(2)

    def update(**values):
        start.wait(timeout=10)
        try:
            return db.update_bed_counts(1, **values)
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=2) as workers:
        a = workers.submit(update, available_icu=9)
        b = workers.submit(update, total_icu=6)
        outcomes = [a.result(timeout=15), b.result(timeout=15)]
    assert outcomes.count(True) == 1
    after = db.get_hospital_by_id(1).bed_status
    assert after.available_icu_beds <= after.total_icu_beds


def test_database_constraint_rejects_invalid_direct_sql():
    from backend.app.models.database import db

    with pytest.raises(ValueError):
        with db.get_connection() as conn:
            conn.execute("UPDATE bed_status SET available_icu_beds=total_icu_beds+1 WHERE hospital_id=1")


def test_legacy_bed_migration_quarantines_invalid_counts(tmp_path):
    import sqlite3
    from backend.app.models.database import DatabaseManager, db

    legacy_path = tmp_path / "legacy.db"
    with sqlite3.connect(db.db_path) as original, sqlite3.connect(legacy_path) as legacy:
        original.backup(legacy)
        legacy.executescript("""
            DROP TRIGGER IF EXISTS bed_capacity_insert;
            DROP TRIGGER IF EXISTS bed_capacity_update;
            DROP TRIGGER IF EXISTS bed_lifecycle_insert;
            DROP TRIGGER IF EXISTS bed_lifecycle_update;
            ALTER TABLE bed_status DROP COLUMN data_source;
            UPDATE bed_status SET available_icu_beds=total_icu_beds+100 WHERE hospital_id=1;
        """)
    # Use an independent manager so the application's singleton stays untouched.
    manager = object.__new__(DatabaseManager)
    manager.__init__(legacy_path)
    bed = manager.get_hospital_by_id(1).bed_status
    assert bed.available_icu_beds == 0
    assert bed.data_source == "unknown"
    assert not bed.is_fresh
    assert len(manager.get_all_hospitals()) == len(db.get_all_hospitals())
    with pytest.raises(ValueError):
        with manager.get_connection() as conn:
            conn.execute("UPDATE bed_status SET available_general_beds=-1 WHERE hospital_id=1")


@pytest.mark.parametrize("demo_mode,source,expected", [
    (True, "demo", True), (True, "staff", True), (True, "unknown", False),
    (False, "demo", False), (False, "unknown", False),
    (False, "staff", True), (False, "scrape", True),
])
def test_shared_availability_predicate_checks_source(monkeypatch, demo_mode, source, expected):
    monkeypatch.setattr("backend.app.models.entities.config", SimpleNamespace(
        DEMO_MODE=demo_mode, BED_MAX_AGE_MINUTES=60,
    ))
    assert hospital(data_source=source).bed_status.is_usable is expected


def test_directory_icu_filter_excludes_stale_and_unknown_reports():
    from backend.app.models.database import db

    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET last_updated=? WHERE hospital_id=1",
                     ((datetime.now(timezone.utc) - timedelta(days=10)).isoformat(),))
        conn.execute("UPDATE bed_status SET data_source='unknown' WHERE hospital_id=2")
    results = db.get_all_hospitals(only_icu_available=True)
    assert results
    assert all(h.id not in {1, 2} for h in results)
    assert all(h.bed_status.is_usable and h.bed_status.available_icu_beds > 0 for h in results)


def test_production_directory_icu_filter_excludes_fresh_demo_and_unknown(monkeypatch):
    from backend.app.models.database import db

    monkeypatch.setattr("backend.app.models.entities.config", SimpleNamespace(
        DEMO_MODE=False, BED_MAX_AGE_MINUTES=60,
    ))
    with db.get_connection() as conn:
        conn.execute("UPDATE bed_status SET data_source='staff' WHERE hospital_id=1")
        conn.execute("UPDATE bed_status SET data_source='unknown' WHERE hospital_id=2")
    results = db.get_all_hospitals(only_icu_available=True)
    assert [h.id for h in results] == [1]
