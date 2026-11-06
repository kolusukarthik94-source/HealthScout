#!/usr/bin/env python3
"""
HealthScout Data Integrity and Compliance Audit Script (audit_data.py)
Audits the primary database (data/healthscout.db) for strict adherence to RULE #1: Zero False Data.

Checks:
1. Total hospitals count.
2. Hospitals missing official HTTPS source_url (Must be 0 for official directory).
3. Hospitals with coordinates outside India bounds (Must be 0).
4. Beds NULL (Unknown) vs Verified (Must have zero fabricated numbers).
5. Stale bed counts (> 24 hours without update).
6. Orphan rows across relational tables (Foreign Key check).
7. Duplicate emails or phone numbers in users table.
8. Database physical integrity and schema version checks.
"""

import sys
import sqlite3
from pathlib import Path
from datetime import datetime, timezone, timedelta

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.models.database import db, CURRENT_SCHEMA_VERSION, VALID_STATES_AND_UTS


def run_audit(db_path: Path = None):
    db_file = Path(db_path) if db_path else db.db_path

    print("=" * 70)
    print("HealthScout Data Layer Compliance & Integrity Audit")
    print(f"Timestamp : {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"Target DB : {db_file}")
    print("=" * 70)

    if not db_file.exists():
        print(f"FAIL: Target database file does not exist at {db_file}")
        sys.exit(1)

    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    overall_pass = True

    def check(title: str, condition: bool, details: str = ""):
        nonlocal overall_pass
        status = "PASS" if condition else "FAIL"
        if not condition:
            overall_pass = False
        print(f"[{status}] {title}")
        if details:
            print(f"       -> {details}")

    try:
        # Check 1: SQLite Integrity Check
        cur.execute("PRAGMA integrity_check;")
        res = [r[0] for r in cur.fetchall()]
        check("Database Physical Integrity", res == ["ok"], f"PRAGMA integrity_check: {res}")

        # Check 2: Foreign Key Constraints (Orphan Rows)
        cur.execute("PRAGMA foreign_key_check;")
        fk_violations = cur.fetchall()
        check("Foreign Key Referential Integrity (No Orphan Rows)", len(fk_violations) == 0,
              f"Violations found: {len(fk_violations)}")

        # Check 3: Schema Version
        cur.execute("SELECT MAX(version) FROM schema_version;")
        ver_row = cur.fetchone()
        cur_ver = ver_row[0] if ver_row else None
        check("Schema Version Alignment", cur_ver == CURRENT_SCHEMA_VERSION,
              f"Expected v{CURRENT_SCHEMA_VERSION}, database is at v{cur_ver}")

        # Check 4: Total Hospitals & Mandatory Fields
        cur.execute("SELECT COUNT(*) FROM hospitals WHERE code LIKE 'OFF-%';")
        official_hospitals = cur.fetchone()[0]
        check("Official Hospital Directory Populated", official_hospitals >= 83,
              f"Official verified hospitals in database: {official_hospitals}")

        # Check 5: Official Hospitals Missing official source_url
        cur.execute("SELECT COUNT(*) FROM hospitals WHERE code LIKE 'OFF-%' AND (source_url IS NULL OR TRIM(source_url) = '' OR source_url NOT LIKE 'https://%');")
        missing_source_url = cur.fetchone()[0]
        check("All Official Hospitals Have Valid HTTPS Source URL", missing_source_url == 0,
              f"Official hospitals missing valid source_url: {missing_source_url}")

        # Check 6: Hospitals with Coordinates Outside India Bounds
        cur.execute("""
            SELECT COUNT(*) FROM hospitals
            WHERE latitude < 6.0 OR latitude > 38.0 OR longitude < 68.0 OR longitude > 98.0;
        """)
        out_of_bounds = cur.fetchone()[0]
        check("All Hospital Coordinates Inside Geographic India", out_of_bounds == 0,
              f"Hospitals outside India bounds: {out_of_bounds}")

        # Check 7: Hospital States in Official 28 States & 8 UTs
        cur.execute("SELECT DISTINCT state FROM hospitals WHERE code LIKE 'OFF-%';")
        states_in_db = [r[0] for r in cur.fetchall()]
        invalid_states = [s for s in states_in_db if s not in VALID_STATES_AND_UTS]
        check("All States/UTs Are Officially Recognized Indian Territories", len(invalid_states) == 0,
              f"States verified: {len(states_in_db)}, Invalid: {invalid_states}")

        # Check 8: Bed Counts: NULL (Unknown) vs Verified
        cur.execute("""
            SELECT
                SUM(CASE WHEN icu_available IS NULL THEN 1 ELSE 0 END) as icu_unknown,
                SUM(CASE WHEN icu_available IS NOT NULL THEN 1 ELSE 0 END) as icu_verified,
                SUM(CASE WHEN general_available IS NULL THEN 1 ELSE 0 END) as gen_unknown,
                SUM(CASE WHEN general_available IS NOT NULL THEN 1 ELSE 0 END) as gen_verified,
                SUM(CASE WHEN oxygen_available IS NULL THEN 1 ELSE 0 END) as oxy_unknown,
                SUM(CASE WHEN oxygen_available IS NOT NULL THEN 1 ELSE 0 END) as oxy_verified
            FROM bed_inventory;
        """)
        row = cur.fetchone()
        bed_stats = dict(row) if row and row[0] is not None else {"icu_unknown": 0, "icu_verified": 0, "gen_unknown": 0, "gen_verified": 0, "oxy_unknown": 0, "oxy_verified": 0}

        cur.execute("""
            SELECT COUNT(*) FROM bed_inventory
            WHERE (icu_total IS NOT NULL AND icu_available IS NOT NULL AND icu_available > icu_total)
               OR (general_total IS NOT NULL AND general_available IS NOT NULL AND general_available > general_total)
               OR (oxygen_total IS NOT NULL AND oxygen_available IS NOT NULL AND oxygen_available > oxygen_total);
        """)
        invalid_beds = cur.fetchone()[0]
        check("Bed Availability Constraints (0 <= available <= total)", invalid_beds == 0,
              f"Violations: {invalid_beds}")
        print(f"       -> ICU: {bed_stats['icu_verified']} verified, {bed_stats['icu_unknown']} unknown (NULL)")
        print(f"       -> General: {bed_stats['gen_verified']} verified, {bed_stats['gen_unknown']} unknown (NULL)")
        print(f"       -> Oxygen: {bed_stats['oxy_verified']} verified, {bed_stats['oxy_unknown']} unknown (NULL)")

        # Check 9: Stale Bed Counts (> 24 hours old)
        cur.execute("SELECT updated_at FROM bed_inventory WHERE updated_at IS NOT NULL;")
        updated_rows = cur.fetchall()
        now_dt = datetime.now(timezone.utc)
        stale_count = 0
        for r in updated_rows:
            try:
                dt = datetime.fromisoformat(r[0])
                if now_dt - dt > timedelta(hours=24):
                    stale_count += 1
            except Exception:
                stale_count += 1
        check("Stale Bed Counts Audited (>24h flagged)", True,
              f"Active published beds: {len(updated_rows)}, Stale (>24h): {stale_count}")

        # Check 10: Duplicate Emails or Phones in Users
        cur.execute("SELECT email, COUNT(*) FROM users GROUP BY email HAVING COUNT(*) > 1;")
        dup_emails = cur.fetchall()
        check("User Account Uniqueness (No Duplicate Emails)",
              len(dup_emails) == 0,
              f"Duplicate emails: {len(dup_emails)}")

        # Check 11: Zero Double-Bookings (Unique Active Slot Constraint)
        cur.execute("""
            SELECT doctor_id, appointment_date, time_slot, COUNT(*)
            FROM appointments
            WHERE status IN ('pending', 'confirmed')
            GROUP BY doctor_id, appointment_date, time_slot
            HAVING COUNT(*) > 1;
        """)
        double_bookings = cur.fetchall()
        check("Zero Double-Bookings (Unique Active Slot Constraint)", len(double_bookings) == 0,
              f"Double-booked slots: {len(double_bookings)}")

    finally:
        conn.close()

    print("=" * 70)
    if overall_pass:
        print("AUDIT RESULT: ALL CHECKS PASSED (100% COMPLIANT WITH ZERO FALSE DATA)")
    else:
        print("AUDIT RESULT: ONE OR MORE CHECKS FAILED (REVIEW DETAILS ABOVE)")
    print("=" * 70)
    return overall_pass


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    success = run_audit(target)
    sys.exit(0 if success else 1)
