"""
HealthScout Relational Database Management Layer
Implements per-operation SQLite connections, transaction support, parameterized SQL,
batch insertions (executemany), relational joins, and automated schema migrations.
"""

import os
import sqlite3
import threading
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

from backend.config import config
from backend.utils.logger import logger
from backend.utils.exceptions import (
    HealthScoutError,
    DatabaseError,
    RecordNotFoundError,
    ValidationError,
    PermissionDenied,
    SlotTaken,
    DatabaseLocked,
    StorageUnavailable,
)
from backend.utils.security import SecurityManager
from backend.utils.contact_validation import validate_name, validate_email, normalize_phone
from backend.app.models.entities import (
    Hospital,
    Doctor,
    BedStatus,
    User,
    UserRole,
    Appointment,
    AppointmentStatus,
)

CURRENT_SCHEMA_VERSION = 1
PRIMARY_VOLUME = Path("/Volumes/HP USB")

VALID_STATES_AND_UTS = {
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
    "Ladakh", "Lakshadweep", "Puducherry"
}


class DatabaseManager:
    """Thread-safe SQLite database manager with ACID transactional support."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super(DatabaseManager, cls).__new__(cls)
        return cls._instance

    def __init__(self, db_path: Optional[Path] = None, enforce_drive_check: bool = True):
        if hasattr(self, "_initialized") and self._initialized:
            return
        self.enforce_drive_check = enforce_drive_check
        self.db_path = db_path or config.DB_PATH
        self.backup_dir = Path(__file__).resolve().parents[3] / "backups"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._db_lock = threading.RLock()
        self._init_database()
        self._initialized = True

    def check_external_drive(self):
        """Halts execution if the configured primary external volume is unmounted."""
        if not getattr(self, "enforce_drive_check", True):
            return
        if str(self.db_path).startswith("/Volumes/HP USB"):
            if not PRIMARY_VOLUME.exists() or not os.path.ismount(str(PRIMARY_VOLUME)):
                msg = f"CRITICAL: Primary storage volume '{PRIMARY_VOLUME}' is not mounted. Refusing to run on fallback path."
                logger.error("StorageUnavailable: %s", msg)
                raise StorageUnavailable(msg)

    @contextmanager
    def get_connection(self):
        """Context manager providing thread-isolated SQLite connections with foreign keys."""
        self.check_external_drive()
        with self._db_lock:
            conn = sqlite3.connect(
                str(self.db_path),
                timeout=5.0,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA busy_timeout = 5000;")
            try:
                yield conn
                conn.commit()
            except (ValueError, LookupError, HealthScoutError):
                conn.rollback()
                raise
            except sqlite3.IntegrityError as e:
                conn.rollback()
                raise ValueError("The record conflicts with an existing record or violates a data constraint.") from e
            except Exception as e:
                conn.rollback()
                logger.error("Database transaction failed (%s)", type(e).__name__)
                raise DatabaseError("Database operation failed.") from e
            finally:
                conn.close()

    def _init_database(self) -> None:
        """Create normalized relational database tables if they do not exist."""
        logger.info("Verifying database schema at %s", self.db_path)
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Hospitals Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS hospitals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    code TEXT UNIQUE NOT NULL,
                    address TEXT NOT NULL,
                    district TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'Telangana',
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    phone TEXT NOT NULL,
                    emergency_phone TEXT NOT NULL,
                    email TEXT,
                    rating REAL DEFAULT 4.5,
                    website TEXT,
                    is_verified INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # 2. Bed Status Table (1-to-1 with Hospital)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bed_status (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hospital_id INTEGER UNIQUE NOT NULL,
                    total_icu_beds INTEGER NOT NULL DEFAULT 0,
                    available_icu_beds INTEGER NOT NULL DEFAULT 0,
                    total_general_beds INTEGER NOT NULL DEFAULT 0,
                    available_general_beds INTEGER NOT NULL DEFAULT 0,
                    oxygen_available INTEGER NOT NULL DEFAULT 1,
                    ventilator_available INTEGER NOT NULL DEFAULT 1,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE CASCADE
                );
            """)

            # 3. Doctors Table (1-to-Many with Hospital)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS doctors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hospital_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    specialty TEXT NOT NULL,
                    qualification TEXT NOT NULL DEFAULT 'MBBS, MD',
                    experience_years INTEGER NOT NULL DEFAULT 5,
                    consultation_fee REAL NOT NULL DEFAULT 500.0,
                    available_days TEXT NOT NULL DEFAULT 'Mon - Sat',
                    contact_phone TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE CASCADE
                );
            """)

            # 4. Users Table (Authentication and RBAC)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'citizen',
                    hospital_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE SET NULL
                );
            """)

            from backend.app.models.verification_schema import migrate
            migrate(conn)

            # 5. Appointments Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hospital_id INTEGER NOT NULL,
                    doctor_id INTEGER NOT NULL,
                    patient_name TEXT NOT NULL,
                    patient_phone TEXT NOT NULL,
                    patient_email TEXT,
                    appointment_date TEXT NOT NULL,
                    time_slot TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE CASCADE,
                    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE
                );
            """)

            # 6. Scrape Audit Logs Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS scrape_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hospital_name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    status TEXT NOT NULL,
                    beds_extracted INTEGER DEFAULT 0,
                    duration_ms INTEGER DEFAULT 0,
                    error_message TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Additive migrations preserve existing records. Legacy bookings remain
            # unowned and visible only to authorized hospital staff.
            for table, additions in {
                "bed_status": {"data_source": "TEXT NOT NULL DEFAULT 'unknown'"},
                "appointments": {"user_id": "INTEGER REFERENCES users(id) ON DELETE SET NULL",
                                 "consultation_fee": "REAL"},
            }.items():
                existing = {r[1] for r in cursor.execute(f"PRAGMA table_info({table})")}
                for column, definition in additions.items():
                    if column not in existing:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

            # Clean storage schema tables & hospital provenance columns
            for col, defn in [
                ("source_name", "TEXT"),
                ("source_url", "TEXT"),
                ("verification_status", "TEXT CHECK(verification_status IN ('UNVERIFIED','SOURCE_LISTED','STAFF_VERIFIED')) DEFAULT 'SOURCE_LISTED'"),
                ("last_verified_at", "TIMESTAMP")
            ]:
                hosp_cols = {r[1] for r in cursor.execute("PRAGMA table_info(hospitals)")}
                if col not in hosp_cols:
                    cursor.execute(f"ALTER TABLE hospitals ADD COLUMN {col} {defn}")

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cursor.execute("INSERT OR REPLACE INTO schema_version (version, applied_at) VALUES (?, CURRENT_TIMESTAMP);", (CURRENT_SCHEMA_VERSION,))

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bed_inventory (
                    hospital_id INTEGER PRIMARY KEY,
                    icu_total INTEGER,
                    icu_available INTEGER,
                    general_total INTEGER,
                    general_available INTEGER,
                    oxygen_total INTEGER,
                    oxygen_available INTEGER,
                    updated_by INTEGER,
                    updated_at TIMESTAMP,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE CASCADE,
                    FOREIGN KEY (updated_by) REFERENCES users(id),
                    CHECK(
                        (icu_total IS NULL OR icu_available IS NULL OR (icu_available >= 0 AND icu_available <= icu_total))
                        AND
                        (general_total IS NULL OR general_available IS NULL OR (general_available >= 0 AND general_available <= general_total))
                        AND
                        (oxygen_total IS NULL OR oxygen_available IS NULL OR (oxygen_available >= 0 AND oxygen_available <= oxygen_total))
                    )
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bed_update_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hospital_id INTEGER NOT NULL,
                    field TEXT NOT NULL,
                    old_value TEXT,
                    new_value TEXT,
                    changed_by INTEGER NOT NULL,
                    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id),
                    FOREIGN KEY (changed_by) REFERENCES users(id)
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS doctor_slots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doctor_id INTEGER NOT NULL,
                    slot_start TEXT NOT NULL,
                    slot_end TEXT NOT NULL,
                    UNIQUE(doctor_id, slot_start),
                    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS hospital_staff (
                    user_id INTEGER NOT NULL,
                    hospital_id INTEGER NOT NULL,
                    approved_by INTEGER,
                    approved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, hospital_id),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE CASCADE,
                    FOREIGN KEY (approved_by) REFERENCES users(id)
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    action TEXT NOT NULL,
                    entity TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at INTEGER NOT NULL
                )
            """)
            cursor.execute("""CREATE TABLE IF NOT EXISTS hospital_applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                kind TEXT NOT NULL CHECK(kind IN ('hospital','staff')),
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
                hospital_id INTEGER REFERENCES hospitals(id),
                reviewed_by INTEGER REFERENCES users(id),
                review_note TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TEXT
            )""")
            cursor.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_pending_hospital_application
                ON hospital_applications(user_id) WHERE status='pending'""")
            cursor.execute("""CREATE TABLE IF NOT EXISTS bed_update_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
                actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                before_census TEXT NOT NULL,
                after_census TEXT NOT NULL,
                recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            # Invalid legacy censuses become unknown until re-entered by staff.
            cursor.execute("""UPDATE bed_status SET
                total_icu_beds = MAX(0, total_icu_beds),
                total_general_beds = MAX(0, total_general_beds),
                available_icu_beds = 0, available_general_beds = 0,
                data_source = 'unknown', last_updated = 'unknown'
                WHERE total_icu_beds < 0 OR total_general_beds < 0
                OR available_icu_beds < 0 OR available_general_beds < 0
                OR available_icu_beds > total_icu_beds
                OR available_general_beds > total_general_beds""")
            for event in ("INSERT", "UPDATE"):
                cursor.execute(f"""CREATE TRIGGER IF NOT EXISTS bed_capacity_{event.lower()}
                    BEFORE {event} ON bed_status
                    WHEN NEW.available_icu_beds < 0 OR NEW.available_general_beds < 0
                         OR NEW.total_icu_beds < 0 OR NEW.total_general_beds < 0
                         OR NEW.available_icu_beds > NEW.total_icu_beds
                         OR NEW.available_general_beds > NEW.total_general_beds
                    BEGIN SELECT RAISE(ABORT, 'Invalid bed capacity'); END""")
                cursor.execute(f"""CREATE TRIGGER IF NOT EXISTS appointment_slot_{event.lower()}
                    BEFORE {event} ON appointments
                    WHEN NEW.status IN ('pending','confirmed') AND EXISTS (
                        SELECT 1 FROM appointments a WHERE a.doctor_id=NEW.doctor_id
                        AND a.appointment_date=NEW.appointment_date AND a.time_slot=NEW.time_slot
                        AND a.status IN ('pending','confirmed') AND a.id != COALESCE(NEW.id, -1)
                    ) BEGIN SELECT RAISE(ABORT, 'Appointment slot is already reserved'); END""")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_appointment_owner ON appointments(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_appointment_slot ON appointments(doctor_id, appointment_date, time_slot)")

            # Create Indexes for fast emergency lookups & specialty filtering
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hosp_district ON hospitals(district);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hosp_geo ON hospitals(latitude, longitude);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_doc_specialty ON doctors(specialty);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_bed_icu ON bed_status(available_icu_beds);")

        from backend.app.models.operations_schema import migrate
        with self.get_connection() as conn:
            migrate(conn)

        # Automatically seed data if hospitals table is empty
        self._ensure_seed_data()
        self._validate_runtime_mode()

    def _validate_runtime_mode(self):
        """Never reuse a demonstration database as a production installation."""
        if config.DEMO_MODE:
            return
        with self.get_connection() as conn:
            if conn.execute("SELECT 1 FROM bed_status WHERE data_source='demo' LIMIT 1").fetchone():
                raise ValueError("Use a separate clean DB_FILENAME with DEMO_MODE=false; this database contains demo records.")
            for username, password in (("admin","admin123"),("rithesh","admin123"),("patient1","citizen123")):
                row=conn.execute("SELECT password_hash FROM users WHERE username=?",(username,)).fetchone()
                if row and SecurityManager.verify_password(password,row["password_hash"]):
                    raise ValueError("Known demo credentials are present. Use a separate clean database for production.")

    # =========================================================================
    # Seeding & Initial Data
    # =========================================================================

    def _ensure_seed_data(self) -> None:
        """Seed realistic hospital records, doctors, bed counts, and admin accounts."""
        if not config.DEMO_MODE:
            return
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM hospitals;")
            count = cursor.fetchone()[0]
            if count > 0:
                return

            logger.info("Initializing database with realistic healthcare sample data...")

            # 1. Seed Admin User
            admin_pwd_hash = SecurityManager.hash_password("admin123")
            citizen_pwd_hash = SecurityManager.hash_password("citizen123")
            cursor.execute("""
                INSERT OR IGNORE INTO users (username, email, password_hash, full_name, role)
                VALUES 
                ('admin', 'admin@healthscout.gov.in', ?, 'Super Administrator', 'superadmin'),
                ('rithesh', 'rithesh@healthscout.gov.in', ?, 'Rithesh (Healthcare Officer)', 'superadmin'),
                ('patient1', 'patient1@example.com', ?, 'Ramesh Kumar (Citizen)', 'citizen');
            """, (admin_pwd_hash, admin_pwd_hash, citizen_pwd_hash))

            # 2. Seed Realistic Regional Hospitals (Hyderabad, Vijayawada, Guntur, Secunderabad, Vizag)
            hospitals_data = [
                (
                    "Apollo Hospitals Jubilee Hills", "APOLLO-JH",
                    "Road No 72, Opposite Bharatiya Vidya Bhavan, Film Nagar, Jubilee Hills, Hyderabad",
                    "Hyderabad", "Telangana", 17.4156, 78.4123,
                    "040-23607777", "1066", "apollo_jh@apollohospitals.com", 4.8, "https://hyderabad.apollohospitals.com"
                ),
                (
                    "Care Hospitals Banjara Hills", "CARE-BH",
                    "Road No 1, Banjara Hills, Hyderabad",
                    "Hyderabad", "Telangana", 17.4143, 78.4482,
                    "040-61656565", "040-61656500", "info@carehospitals.com", 4.7, "https://www.carehospitals.com"
                ),
                (
                    "KIMS Hospitals Secunderabad", "KIMS-SEC",
                    "1-8-31/1, Minister Road, Krishna Nagar Colony, Begumpet, Secunderabad",
                    "Secunderabad", "Telangana", 17.4375, 78.4877,
                    "040-44885000", "040-44885111", "contact@kimshospitals.com", 4.6, "https://www.kimshospitals.com"
                ),
                (
                    "Yashoda Hospitals Somajiguda", "YASHODA-SOM",
                    "Raj Bhavan Rd, Matha Nagar, Somajiguda, Hyderabad",
                    "Hyderabad", "Telangana", 17.4242, 78.4578,
                    "040-45674567", "040-45671122", "somajiguda@yashodamail.com", 4.7, "https://www.yashodahospitals.com"
                ),
                (
                    "Rainbow Children's Hospital", "RAINBOW-BANJ",
                    "Road No 2, Banjara Hills, Hyderabad",
                    "Hyderabad", "Telangana", 17.4189, 78.4312,
                    "040-44665555", "1800-2122", "info@rainbowhospitals.in", 4.9, "https://www.rainbowhospitals.in"
                ),
                (
                    "AIIMS Mangalagiri (Guntur)", "AIIMS-MG",
                    "NH-16, Mangalagiri, Guntur District",
                    "Guntur", "Andhra Pradesh", 16.4357, 80.5658,
                    "08645-280000", "08645-280108", "director@aiimsmangalagiri.edu.in", 4.8, "https://www.aiimsmangalagiri.edu.in"
                ),
                (
                    "Ramesh Hospitals Vijayawada", "RAMESH-VIJ",
                    "Near ITI College, Ring Road, Vijayawada",
                    "Vijayawada", "Andhra Pradesh", 16.5186, 80.6480,
                    "0866-2488888", "105711", "care@rameshhospitals.com", 4.6, "https://www.rameshhospitals.com"
                ),
                (
                    "Manipal Hospital Tadepalli", "MANIPAL-VIJ",
                    "Near Kanakadurga Varadhi, Tadepalli, Guntur / Vijayawada Border",
                    "Vijayawada", "Andhra Pradesh", 16.4862, 80.6120,
                    "08645-224466", "08645-224499", "info.vij@manipalhospitals.com", 4.5, "https://www.manipalhospitals.com"
                ),
                (
                    "NIMS (Nizam's Institute of Medical Sciences)", "NIMS-PUNJ",
                    "Punjagutta, Hyderabad",
                    "Hyderabad", "Telangana", 17.4220, 78.4520,
                    "040-23489000", "040-23489244", "nims@telangana.gov.in", 4.4, "https://nims.edu.in"
                ),
                (
                    "Government General Hospital (GGH) Guntur", "GGH-GNT",
                    "Sambasiva Pet, Guntur",
                    "Guntur", "Andhra Pradesh", 16.3067, 80.4365,
                    "0863-2220000", "108", "gghguntur@ap.gov.in", 4.2, "https://dme.ap.nic.in"
                ),
                (
                    "NRI General Hospital", "NRI-GNT",
                    "Chinakakani, Guntur",
                    "Guntur", "Andhra Pradesh", 16.4300, 80.5500,
                    "08645-230101","230102", "gghguntur@ap.gov.in", 4.8, "https://www.nrias.ac.in/generalhospital"
                )
            ]

            # Demonstrates syllabus requirement: Batch insertion using list of tuples (executemany)
            cursor.executemany("""
                INSERT INTO hospitals (name, code, address, district, state, latitude, longitude, phone, emergency_phone, email, rating, website)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, hospitals_data)

            # 3. Seed Bed Status for each hospital
            bed_status_data = [
                # (hospital_id, total_icu, avail_icu, total_gen, avail_gen, o2, vent)
                (1, 45, 12, 350, 84, 1, 1),
                (2, 30, 8, 220, 45, 1, 1),
                (3, 40, 0, 300, 28, 1, 1),  # Simulated full ICU for realistic triage test
                (4, 35, 14, 280, 72, 1, 1),
                (5, 25, 9, 150, 38, 1, 1),
                (6, 60, 22, 500, 140, 1, 1),
                (7, 30, 6, 200, 42, 1, 1),
                (8, 28, 7, 180, 50, 1, 1),
                (9, 50, 4, 600, 15, 1, 1),
                (10, 40, 18, 450, 95, 1, 1),
            ]
            cursor.executemany("""
                INSERT INTO bed_status (hospital_id, total_icu_beds, available_icu_beds, total_general_beds, available_general_beds, oxygen_available, ventilator_available)
                VALUES (?, ?, ?, ?, ?, ?, ?);
            """, bed_status_data)

            cursor.execute("UPDATE bed_status SET data_source = 'demo'")
            cursor.execute("UPDATE hospitals SET is_verified = 0")

            # 4. Seed Doctors across medical specialties
            doctors_data = [
                (1, "Dr. K. S. Somaraju", "Cardiology", "MBBS, MD, DM (Cardio)", 18, 1000.0, "Mon, Wed, Fri", "040-23607771"),
                (1, "Dr. B. Ramanathan", "Orthopedics", "MBBS, MS (Ortho), MCh", 14, 900.0, "Tue, Thu, Sat", "040-23607772"),
                (1, "Dr. Anita Desai", "Neurology", "MBBS, MD, DM (Neuro)", 12, 1100.0, "Mon - Fri", "040-23607773"),
                (2, "Dr. D. Nageshwar Rao", "Cardiology", "MBBS, MD, DNB", 20, 850.0, "Mon - Sat", "040-61656511"),
                (2, "Dr. S. Venkat Reddy", "Ophthalmology", "MBBS, MS (Ophthal)", 15, 600.0, "Mon, Wed, Sat", "040-61656512"),
                (2, "Dr. Sunita Varma", "General Medicine", "MBBS, MD (Gen Med)", 10, 500.0, "Mon - Sat", "040-61656513"),
                (3, "Dr. Pradeep Kumar", "Pulmonology", "MBBS, MD (Chest), FCCP", 16, 950.0, "Tue, Thu, Sat", "040-44885011"),
                (3, "Dr. M. Sridhar", "Orthopedics", "MBBS, MS (Ortho)", 11, 750.0, "Mon - Fri", "040-44885012"),
                (4, "Dr. V. Rajashekar", "Cardiology", "MBBS, MD, DM", 22, 1200.0, "Mon - Sat", "040-45674511"),
                (4, "Dr. Geeta Krishna", "Gynecology", "MBBS, MS (OBG), DGO", 17, 800.0, "Mon - Fri", "040-45674512"),
                (5, "Dr. Dinesh Kumar Chirla", "Pediatrics", "MBBS, MD (Ped), DNB", 19, 900.0, "Mon - Sat", "040-44665511"),
                (5, "Dr. Preethi Sharma", "Pediatrics", "MBBS, DCH, DNB", 8, 700.0, "Mon - Fri", "040-44665512"),
                (6, "Dr. Rakesh Gupta", "Emergency Care", "MBBS, MD (Emergency)", 12, 400.0, "All Days (24/7)", "08645-280011"),
                (6, "Dr. Lakshmi Prasanna", "General Medicine", "MBBS, MD", 9, 300.0, "Mon - Sat", "08645-280012"),
                (7, "Dr. P. Ramesh Babu", "Cardiology", "MBBS, MD, DM (Cardio)", 25, 800.0, "Mon, Wed, Fri", "0866-2488811"),
                (7, "Dr. K. Srinivas Rao", "Neurology", "MBBS, MD, DM", 14, 750.0, "Tue, Thu, Sat", "0866-2488812"),
                (8, "Dr. T. Sudhakar", "Orthopedics", "MBBS, MS (Ortho)", 13, 700.0, "Mon - Sat", "08645-224411"),
                (9, "Dr. K. Manohar", "General Medicine", "MBBS, MD", 21, 200.0, "Mon - Sat", "040-23489011"),
                (10, "Dr. P. V. Ramana", "Emergency Care", "MBBS, MS", 15, 100.0, "All Days", "0863-2220011"),
            ]
            cursor.executemany("""
                INSERT INTO doctors (hospital_id, name, specialty, qualification, experience_years, consultation_fee, available_days, contact_phone)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, doctors_data)

            logger.info("Successfully seeded database with 11 hospitals, 19 doctors, and full bed counts.")

    # =========================================================================
    # Hospital CRUD and Relational Queries
    # =========================================================================

    def get_all_hospitals(
        self,
        district: Optional[str] = None,
        specialty: Optional[str] = None,
        only_icu_available: bool = False,
        search_query: Optional[str] = None,
        sort_by: Optional[str] = None,
    ) -> List[Hospital]:
        """
        Query hospitals with relational bed statuses and doctors.
        Supports filtering by district, doctor specialty, ICU availability, search term, and sorting.
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            query = """
                SELECT DISTINCT 
                    h.id, h.name, h.code, h.address, h.district, h.state,
                    h.latitude, h.longitude, h.phone, h.emergency_phone,
                    h.email, h.rating, h.website, h.is_verified, h.created_at,
                    b.id as bed_id, b.total_icu_beds, b.available_icu_beds,
                    b.total_general_beds, b.available_general_beds,
                    b.oxygen_available, b.ventilator_available, b.last_updated, b.data_source, b.cleaning_icu_beds, b.cleaning_general_beds, b.maintenance_icu_beds, b.maintenance_general_beds
                FROM hospitals h
                LEFT JOIN bed_status b ON h.id = b.hospital_id
                LEFT JOIN doctors d ON h.id = d.hospital_id AND d.is_active=1
                WHERE 1=1
            """
            params: List[Any] = []

            if district and district.strip() and district.lower() != "all":
                query += " AND LOWER(h.district) = LOWER(?)"
                params.append(district.strip())

            if specialty and specialty.strip() and specialty.lower() != "all":
                query += " AND LOWER(d.specialty) = LOWER(?)"
                params.append(specialty.strip())

            if only_icu_available:
                query += " AND b.available_icu_beds > 0"

            if search_query and search_query.strip():
                # Each word may match a different public field (e.g. "cardiology
                # Hyderabad"). Escape LIKE wildcards so user text stays literal.
                fields = ('h.name', 'h.code', 'h.address', 'h.district', 'h.state',
                          'd.name', 'd.specialty')
                for word in search_query.lower().split():
                    literal = word.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
                    query += ' AND (' + ' OR '.join(f"LOWER({field}) LIKE ? ESCAPE '\\'" for field in fields) + ')'
                    params.extend([f'%{literal}%'] * len(fields))

            if sort_by == "beds":
                query += " ORDER BY b.available_icu_beds DESC, b.available_general_beds DESC;"
            elif sort_by == "rating":
                query += " ORDER BY h.rating DESC, b.available_icu_beds DESC;"
            elif sort_by == "name":
                query += " ORDER BY h.name ASC;"
            else:
                query += " ORDER BY h.rating DESC, b.available_icu_beds DESC;"

            cursor.execute(query, params)
            rows = cursor.fetchall()

            hospitals: List[Hospital] = []
            seen_ids = set()

            for row in rows:
                hosp_id = row["id"]
                if hosp_id in seen_ids:
                    continue
                seen_ids.add(hosp_id)

                bed_status = None
                if row["bed_id"] is not None:
                    bed_status = BedStatus(
                        id=row["bed_id"],
                        hospital_id=hosp_id,
                        total_icu_beds=row["total_icu_beds"],
                        available_icu_beds=row["available_icu_beds"],
                        total_general_beds=row["total_general_beds"],
                        available_general_beds=row["available_general_beds"],
                        oxygen_available=bool(row["oxygen_available"]),
                        ventilator_available=bool(row["ventilator_available"]),
                        last_updated=str(row["last_updated"]),
                        data_source=row["data_source"],
                        **{f"{state}_{kind}_beds":row[f"{state}_{kind}_beds"] for state in ("cleaning","maintenance") for kind in ("icu","general")},
                    )

                hosp = Hospital(
                    id=hosp_id,
                    name=row["name"],
                    code=row["code"],
                    address=row["address"],
                    district=row["district"],
                    state=row["state"],
                    latitude=row["latitude"],
                    longitude=row["longitude"],
                    phone=row["phone"],
                    emergency_phone=row["emergency_phone"],
                    email=row["email"],
                    rating=row["rating"],
                    website=row["website"],
                    is_verified=bool(row["is_verified"]),
                    created_at=str(row["created_at"]),
                    bed_status=bed_status,
                )
                doctor_rows = conn.execute("SELECT * FROM doctors WHERE hospital_id=? AND is_active=1 ORDER BY specialty, id", (hosp_id,)).fetchall()
                hosp.doctors = [Doctor(**dict(d)) for d in doctor_rows]
                hospitals.append(hosp)

            if only_icu_available:
                hospitals = [h for h in hospitals if h.bed_status and h.bed_status.is_usable]
            return hospitals

    def get_hospital_by_id(self, hospital_id: int) -> Optional[Hospital]:
        """Fetch a specific hospital by ID with its bed status and doctors."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    h.id, h.name, h.code, h.address, h.district, h.state,
                    h.latitude, h.longitude, h.phone, h.emergency_phone,
                    h.email, h.rating, h.website, h.is_verified, h.created_at,
                    b.id as bed_id, b.total_icu_beds, b.available_icu_beds,
                    b.total_general_beds, b.available_general_beds,
                    b.oxygen_available, b.ventilator_available, b.last_updated, b.data_source, b.cleaning_icu_beds, b.cleaning_general_beds, b.maintenance_icu_beds, b.maintenance_general_beds
                FROM hospitals h
                LEFT JOIN bed_status b ON h.id = b.hospital_id
                WHERE h.id = ?;
            """, (hospital_id,))
            row = cursor.fetchone()
            if not row:
                return None

            bed_status = None
            if row["bed_id"] is not None:
                bed_status = BedStatus(
                    id=row["bed_id"],
                    hospital_id=hospital_id,
                    total_icu_beds=row["total_icu_beds"],
                    available_icu_beds=row["available_icu_beds"],
                    total_general_beds=row["total_general_beds"],
                    available_general_beds=row["available_general_beds"],
                    oxygen_available=bool(row["oxygen_available"]),
                    ventilator_available=bool(row["ventilator_available"]),
                    last_updated=str(row["last_updated"]),
                        data_source=row["data_source"],
                        **{f"{state}_{kind}_beds":row[f"{state}_{kind}_beds"] for state in ("cleaning","maintenance") for kind in ("icu","general")},
                )

            # Fetch doctors
            cursor.execute("""
                SELECT * FROM doctors
                WHERE hospital_id = ? AND is_active=1
                ORDER BY specialty, experience_years DESC;
            """, (hospital_id,))
            doc_rows = cursor.fetchall()
            doctors = [
                Doctor(
                    id=d["id"],
                    hospital_id=d["hospital_id"],
                    name=d["name"],
                    specialty=d["specialty"],
                    qualification=d["qualification"],
                    experience_years=d["experience_years"],
                    consultation_fee=d["consultation_fee"],
                    available_days=d["available_days"],
                    contact_phone=d["contact_phone"],
                    schedule_json=d["schedule_json"], is_active=d["is_active"],
                    created_at=str(d["created_at"]),
                )
                for d in doc_rows
            ]

            return Hospital(
                id=row["id"],
                name=row["name"],
                code=row["code"],
                address=row["address"],
                district=row["district"],
                state=row["state"],
                latitude=row["latitude"],
                longitude=row["longitude"],
                phone=row["phone"],
                emergency_phone=row["emergency_phone"],
                email=row["email"],
                rating=row["rating"],
                website=row["website"],
                is_verified=bool(row["is_verified"]),
                created_at=str(row["created_at"]),
                bed_status=bed_status,
                doctors=doctors,
            )

    def update_bed_counts(self, hospital_id: int, available_icu=None,
                          available_general=None, total_icu=None, total_general=None,
                          data_source="staff", oxygen_available=None, ventilator_available=None,
                          actor_user_id=None, expected_revision=None, **categories):
        """Validate a census transaction. Partial reports retain the old observation time."""
        if data_source not in {"staff", "scrape", "demo"}:
            raise ValueError("Unknown census source")
        if data_source == "demo" and not config.DEMO_MODE:
            raise ValueError("Demo updates are disabled")
        values = {"available_icu_beds": available_icu, "available_general_beds": available_general,
                  "total_icu_beds": total_icu, "total_general_beds": total_general}
        allowed = {f"{state}_{kind}_beds" for state in ("cleaning","maintenance") for kind in ("icu","general")}
        if set(categories) - allowed:
            raise ValueError("Unknown bed category")
        values.update(categories)
        for value in values.values():
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                raise ValueError("Bed counts must be nonnegative integers")
        with self.get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if actor_user_id is not None:
                actor = conn.execute('SELECT role,hospital_id,is_active FROM users WHERE id=?', (actor_user_id,)).fetchone()
                if not actor or not actor['is_active'] or not (actor['role'] == 'superadmin' or
                        (actor['role'] in ('hospital_admin','bed_operator') and actor['hospital_id'] == hospital_id)):
                    raise ValueError('You cannot update this hospital.')
            row = conn.execute("SELECT * FROM bed_status WHERE hospital_id=?", (hospital_id,)).fetchone()
            if row is None:
                return False
            if data_source == "demo" and row["data_source"] != "demo":
                raise ValueError("Sample portals can only update existing demo hospital records.")
            if expected_revision is not None:
                revision=conn.execute('SELECT COALESCE(MAX(id),0) FROM bed_update_audit WHERE hospital_id=?',(hospital_id,)).fetchone()[0]
                if revision!=expected_revision:
                    raise ValueError('Another bed update was saved. Refresh this page before replacing the census.')
            from backend.app.services.official_directory import source_for
            code=conn.execute('SELECT code FROM hospitals WHERE id=?',(hospital_id,)).fetchone()[0]
            if source_for(code) and (data_source!='staff' or actor_user_id is None):
                raise ValueError('Official-directory hospitals require a report from authorised staff.')
            merged = dict(row)
            merged.update({k:v for k,v in values.items() if v is not None})
            if merged["available_icu_beds"] > merged["total_icu_beds"] or merged["available_general_beds"] > merged["total_general_beds"]:
                raise ValueError("Available beds cannot exceed total capacity")
            for kind in ("icu","general"):
                if sum(merged[f"{state}_{kind}_beds"] for state in ("available","cleaning","maintenance")) > merged[f"total_{kind}_beds"]:
                    raise ValueError("Ready, cleaning and maintenance counts exceed total capacity")
            full_snapshot = available_icu is not None and available_general is not None
            # Seeded data stays demo even when manually edited in a demo installation.
            source = "demo" if config.DEMO_MODE and row["data_source"] == "demo" else data_source
            timestamp = datetime.now(timezone.utc).isoformat() if full_snapshot else row["last_updated"]
            conn.execute("""UPDATE bed_status SET available_icu_beds=?, available_general_beds=?,
                total_icu_beds=?, total_general_beds=?, oxygen_available=?, ventilator_available=?,
                cleaning_icu_beds=?, cleaning_general_beds=?, maintenance_icu_beds=?, maintenance_general_beds=?,
                last_updated=?, data_source=? WHERE hospital_id=?""", (
                merged["available_icu_beds"], merged["available_general_beds"],
                merged["total_icu_beds"], merged["total_general_beds"],
                row["oxygen_available"] if oxygen_available is None else int(oxygen_available),
                row["ventilator_available"] if ventilator_available is None else int(ventilator_available),
                merged["cleaning_icu_beds"],merged["cleaning_general_beds"],merged["maintenance_icu_beds"],merged["maintenance_general_beds"],
                timestamp, source if full_snapshot else (row["data_source"] if source == row["data_source"] else "unknown"), hospital_id))
            after = conn.execute('SELECT * FROM bed_status WHERE hospital_id=?', (hospital_id,)).fetchone()
            conn.execute('''INSERT INTO bed_update_audit(hospital_id,actor_user_id,before_census,after_census)
                VALUES (?,?,?,?)''', (hospital_id, actor_user_id, json.dumps(dict(row)), json.dumps(dict(after))))
            return True

    def get_all_districts(self) -> List[str]:
        """Return distinct list of available districts."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT district FROM hospitals ORDER BY district;")
            return [row[0] for row in cursor.fetchall() if row[0]]

    def get_all_specialties(self) -> List[str]:
        """Return distinct set of doctor specialties (demonstrates Python Set)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT specialty FROM doctors WHERE is_active=1 ORDER BY specialty;")
            # Using set to guarantee uniqueness
            specialties_set = {row[0] for row in cursor.fetchall() if row[0]}
            return sorted(list(specialties_set))

    # =========================================================================
    # User & Authentication Operations
    # =========================================================================

    def get_user_by_username(self, username: str) -> Optional[User]:
        """Fetch user record by username."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT *
                FROM users WHERE username = ?;
            """, (username,))
            row = cursor.fetchone()
            if not row:
                return None
            return User(
                id=row["id"],
                username=row["username"],
                email=row["email"],
                password_hash=row["password_hash"],
                full_name=row["full_name"],
                role=UserRole(row["role"]),
                is_active=bool(row["is_active"]),
                hospital_id=row["hospital_id"],
                created_at=str(row["created_at"]),
            )

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Resolve an unambiguous email without changing existing account names."""
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT username FROM users WHERE lower(email) = lower(?) LIMIT 2",
                (email.strip(),),
            ).fetchall()
        # Legacy databases may contain case-variant emails; never pick an account arbitrarily.
        return self.get_user_by_username(rows[0]["username"]) if len(rows) == 1 else None

    def create_user(
        self,
        username: str,
        email: str,
        password: str,
        full_name: str,
        role: UserRole = UserRole.CITIZEN,
        hospital_id: Optional[int] = None,
    ) -> User:
        """Create a new user with salted hashed password."""
        pwd_hash = SecurityManager.hash_password(password)
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO users (username, email, password_hash, full_name, role, hospital_id)
                    VALUES (?, ?, ?, ?, ?, ?);
                """, (username, email, pwd_hash, full_name, role.value, hospital_id))
            except sqlite3.IntegrityError as exc:
                if "UNIQUE constraint failed: users.email" in str(exc):
                    raise ValueError("An account with this email already exists. Sign in or use a different email address.") from exc
                if "UNIQUE constraint failed: users.username" in str(exc):
                    raise ValueError("That username is already registered. Sign in or choose another username.") from exc
                raise
            new_id = cursor.lastrowid
            return User(
                id=new_id,
                username=username,
                email=email,
                password_hash=pwd_hash,
                full_name=full_name,
                role=role,
                hospital_id=hospital_id,
            )

    def get_user_by_id(self, user_id):
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            return User(**dict(row)) if row else None

    def update_password_hash(self, user_id, password_hash):
        with self.get_connection() as conn:
            conn.execute("UPDATE users SET password_hash=? WHERE id=?", (password_hash,user_id))

    def save_session(self, token_hash, user_id, expires_at):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at <= CAST(strftime('%s','now') AS INTEGER)")
            conn.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES (?,?,?)", (token_hash,user_id,expires_at))

    def get_session_user(self, token_hash, now):
        with self.get_connection() as conn:
            row = conn.execute("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                WHERE s.token_hash=? AND s.expires_at>? AND u.is_active=1""", (token_hash,now)).fetchone()
            return User(**dict(row)) if row else None

    def delete_session(self, token_hash):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))

    # =========================================================================
    # Appointments
    # =========================================================================

    def create_appointment(self, hospital_id, doctor_id, patient_name, patient_phone,
                           patient_email, appointment_date, time_slot, reason,
                           user_id=None, consultation_fee=None):
        """Atomically reserve a slot after shared service validation."""
        if user_id is None:
            raise ValueError("A booking owner is required")
        with self.get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            from backend.app.services.inbox import expire_pending, notify_booking
            from backend.app.services.schedules import check_slot
            expire_pending(conn)
            doctor = conn.execute("SELECT * FROM doctors WHERE id=? AND is_active=1", (doctor_id,)).fetchone()
            if not doctor or doctor["hospital_id"] != hospital_id:
                raise ValueError("The doctor does not belong to this hospital")
            check_slot(conn,doctor,appointment_date,time_slot)
            if not conn.execute("SELECT 1 FROM users WHERE id=? AND is_active=1", (user_id,)).fetchone():
                raise ValueError("A valid booking owner is required")
            conflict = conn.execute("""SELECT 1 FROM appointments WHERE doctor_id=?
                AND appointment_date=? AND time_slot=? AND status IN ('pending','confirmed')""",
                (doctor_id, appointment_date, time_slot)).fetchone()
            if conflict:
                raise ValueError("This appointment slot is already reserved. Choose another slot.")
            fee = doctor["consultation_fee"]
            if consultation_fee is not None and consultation_fee != fee:
                raise ValueError("Consultation fee changed. Refresh the doctor page before booking.")
            cursor = conn.execute("""INSERT INTO appointments (hospital_id, doctor_id, patient_name,
                patient_phone, patient_email, appointment_date, time_slot, reason, status, user_id, consultation_fee, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)""",
                (hospital_id, doctor_id, patient_name, patient_phone, patient_email,
                 appointment_date, time_slot, reason, user_id, fee, int(time.time()) + config.PENDING_BOOKING_MINUTES*60))
            appointment_id = cursor.lastrowid
            notify_booking(conn,appointment_id,"pending")
        return self.get_appointment_by_id(appointment_id)

    def expire_pending_appointments(self):
        from backend.app.services.inbox import expire_pending
        with self.get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            return expire_pending(conn)

    @staticmethod
    def _appointment_select():
        return """SELECT a.*, h.name AS hospital_name, d.name AS doctor_name,
                  d.specialty AS doctor_specialty FROM appointments a
                  JOIN hospitals h ON h.id=a.hospital_id JOIN doctors d ON d.id=a.doctor_id"""

    def get_all_appointments(self, limit=50, patient_phone=None, user_id=None, hospital_id=None):
        self.expire_pending_appointments()
        query = self._appointment_select() + " WHERE 1=1"
        params = []
        for column, value in (("user_id",user_id),("hospital_id",hospital_id),("patient_phone",patient_phone)):
            if value is not None:
                query += f" AND a.{column}=?"
                params.append(value)
        query += " ORDER BY a.id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 1000)))
        with self.get_connection() as conn:
            return [Appointment(**dict(row)) for row in conn.execute(query, params).fetchall()]

    def get_appointments_for_hospital(self, hospital_id):
        return self.get_all_appointments(limit=1000, hospital_id=hospital_id)

    def get_appointment_by_id(self, appointment_id):
        self.expire_pending_appointments()
        with self.get_connection() as conn:
            row = conn.execute(self._appointment_select()+" WHERE a.id=?", (appointment_id,)).fetchone()
            return Appointment(**dict(row)) if row else None

    def update_appointment_status(self, appointment_id, status, actor_user_id=None):
        transitions = {"pending":{"confirmed","cancelled"}, "confirmed":{"completed","cancelled"},
                       "completed":set(), "cancelled":set()}
        with self.get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            from backend.app.services.inbox import expire_pending, notify_booking
            expire_pending(conn)
            row = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
            if not row:
                return False
            if actor_user_id is not None:
                actor=conn.execute("SELECT * FROM users WHERE id=? AND is_active=1",(actor_user_id,)).fetchone()
                owner=actor and actor["id"]==row["user_id"] and status=="cancelled"
                staff=actor and (actor["role"]=="superadmin" or (actor["role"] in ("hospital_admin","receptionist") and actor["hospital_id"]==row["hospital_id"]))
                if not (owner or staff):
                    raise ValueError("You cannot update this appointment.")
            if status == row["status"]:
                return True
            if status not in transitions.get(row["status"], set()):
                raise ValueError("That appointment status transition is not allowed")
            conn.execute("UPDATE appointments SET status=? WHERE id=?", (status, appointment_id))
            notify_booking(conn,appointment_id,status)
            return True

    # =========================================================================
    # Scrape Logs & Auditing
    # =========================================================================

    def log_scrape_action(
        self,
        hospital_name: str,
        url: str,
        status: str,
        beds_extracted: int,
        duration_ms: int,
        error_message: Optional[str] = None,
    ) -> None:
        """Audit logging of web scraping attempts (success and failure)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO scrape_logs (hospital_name, url, status, beds_extracted, duration_ms, error_message)
                VALUES (?, ?, ?, ?, ?, ?);
            """, (hospital_name, url, status, beds_extracted, duration_ms, error_message))

    def get_recent_scrape_logs(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve recent scrape execution logs."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, hospital_name, url, status, beds_extracted, duration_ms, error_message, timestamp
                FROM scrape_logs
                ORDER BY id DESC
                LIMIT ?;
            """, (limit,))
            return [dict(r) for r in cursor.fetchall()]

    # =========================================================================
    # Database Backup & Restore
    # =========================================================================

    def export_database_json(self) -> Dict[str, Any]:
        """Export entire database state to structured JSON for backup."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM hospitals;")
            hospitals = [dict(r) for r in cursor.fetchall()]
            cursor.execute("SELECT * FROM bed_status;")
            bed_status = [dict(r) for r in cursor.fetchall()]
            cursor.execute("SELECT * FROM doctors;")
            doctors = [dict(r) for r in cursor.fetchall()]
            return {
                "version": config.APP_VERSION,
                "exported_at": datetime.now().isoformat(),
                "hospitals": hospitals,
                "bed_status": bed_status,
                "doctors": doctors,
            }

    # =========================================================================
    # Clean Zero-False-Data Storage Engine Methods
    # =========================================================================

    def create_backup(self) -> Optional[Path]:
        """Creates an atomic timestamped backup using sqlite3.backup() and keeps the last 10."""
        if not self.db_path.exists():
            return None
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_file = self.backup_dir / f"healthscout_backup_{timestamp}.db"
        with self._db_lock:
            src = sqlite3.connect(str(self.db_path))
            dst = sqlite3.connect(str(backup_file))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
        # Prune older backups keeping last 10
        backups = sorted(self.backup_dir.glob("healthscout_backup_*.db"), key=lambda p: p.stat().st_mtime)
        while len(backups) > 10:
            oldest = backups.pop(0)
            try:
                oldest.unlink()
            except OSError:
                pass
        return backup_file

    def run_health_check(self) -> Dict[str, Any]:
        """Runs startup health checks: integrity_check, foreign_key_check, schema_version."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("PRAGMA integrity_check;")
            integrity_rows = [r[0] for r in cur.fetchall()]
            if integrity_rows != ["ok"]:
                raise DatabaseError(f"Database integrity check failed: {integrity_rows}")

            cur.execute("PRAGMA foreign_key_check;")
            fk_rows = cur.fetchall()
            if fk_rows:
                raise DatabaseError(f"Foreign key constraint violation: {len(fk_rows)} orphaned references")

            cur.execute("SELECT MAX(version) FROM schema_version;")
            row = cur.fetchone()
            current_ver = row[0] if row else None
            if current_ver != CURRENT_SCHEMA_VERSION:
                raise DatabaseError(f"Schema version mismatch: v{current_ver} vs v{CURRENT_SCHEMA_VERSION}")

            return {"ok": True, "status": "HEALTHY", "version": current_ver}

    def seed_hospitals(self, records: List[Dict[str, Any]], dry_run: bool = False) -> Dict[str, Any]:
        """Validates and idempotently upserts official hospitals without false data."""
        self.check_external_drive()
        if not dry_run:
            self.create_backup()

        inserted = 0
        updated = 0
        rejected = 0
        rejection_details = []
        validated_rows = []

        for idx, row in enumerate(records):
            name = (row.get("name") or "").strip()
            state = (row.get("state") or "").strip()
            district = (row.get("district") or row.get("city") or "").strip()
            address = (row.get("address") or "").strip()
            phone = (row.get("phone") or "").strip()
            source_name = (row.get("source_name") or "").strip()
            source_url = (row.get("source_url") or "").strip()
            code = (row.get("code") or f"OFF-{district[:3].upper()}-{idx+1}").strip()
            lat = row.get("latitude") if row.get("latitude") is not None else row.get("lat")
            lng = row.get("longitude") if row.get("longitude") is not None else row.get("lng")

            if not name or not state or not district or not address or not source_name:
                rejected += 1
                rejection_details.append(f"Row {idx+1} ('{name or 'Unknown'}'): Missing essential identity fields.")
                continue

            if not source_url:
                rejected += 1
                rejection_details.append(f"Row {idx+1} ('{name}'): Missing official source_url.")
                continue
            parsed_url = urlsplit(source_url)
            if parsed_url.scheme != "https" or not parsed_url.hostname:
                rejected += 1
                rejection_details.append(f"Row {idx+1} ('{name}'): source_url must be a valid public HTTPS URL.")
                continue

            if state not in VALID_STATES_AND_UTS:
                rejected += 1
                rejection_details.append(f"Row {idx+1} ('{name}'): Invalid state/UT '{state}'. Must be an Indian State or UT.")
                continue

            try:
                lat_f = float(lat)
                lng_f = float(lng)
                if not (6.0 <= lat_f <= 38.0 and 68.0 <= lng_f <= 98.0):
                    rejected += 1
                    rejection_details.append(f"Row {idx+1} ('{name}'): Coordinates ({lat}, {lng}) outside India bounds.")
                    continue
            except (ValueError, TypeError):
                rejected += 1
                rejection_details.append(f"Row {idx+1} ('{name}'): Coordinates are not valid numeric floats.")
                continue

            validated_rows.append({
                "name": name, "code": code, "state": state, "district": district,
                "address": address, "lat": lat_f, "lng": lng_f, "phone": phone or None,
                "source_name": source_name, "source_url": source_url,
                "verification_status": "SOURCE_LISTED",
                "last_verified_at": datetime.now(timezone.utc).isoformat(),
            })

        if dry_run:
            return {
                "dry_run": True,
                "total_input": len(records),
                "validated": len(validated_rows),
                "rejected": rejected,
                "rejection_details": rejection_details,
            }

        with self.get_connection() as conn:
            cur = conn.cursor()
            for row in validated_rows:
                cur.execute("SELECT id FROM hospitals WHERE code = ? OR (name = ? AND state = ?);",
                            (row["code"], row["name"], row["state"]))
                existing = cur.fetchone()
                if existing:
                    h_id = existing[0]
                    cur.execute("""
                        UPDATE hospitals
                        SET district = ?, address = ?, latitude = ?, longitude = ?, phone = ?,
                            source_name = ?, source_url = ?, verification_status = ?, last_verified_at = ?
                        WHERE id = ?;
                    """, (
                        row["district"], row["address"], row["lat"], row["lng"], row["phone"],
                        row["source_name"], row["source_url"], row["verification_status"],
                        row["last_verified_at"], h_id
                    ))
                    updated += 1
                else:
                    cur.execute("""
                        INSERT INTO hospitals (name, code, state, district, address, latitude, longitude, phone,
                                              emergency_phone, rating, source_name, source_url, verification_status, last_verified_at, is_verified)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', NULL, ?, ?, ?, ?, 1);
                    """, (
                        row["name"], row["code"], row["state"], row["district"], row["address"], row["lat"], row["lng"],
                        row["phone"], row["source_name"], row["source_url"], row["verification_status"],
                        row["last_verified_at"]
                    ))
                    h_id = cur.lastrowid
                    inserted += 1

                cur.execute("INSERT OR IGNORE INTO bed_inventory (hospital_id) VALUES (?);", (h_id,))

        return {
            "ok": True,
            "dry_run": False,
            "total_input": len(records),
            "inserted": inserted,
            "updated": updated,
            "rejected": rejected,
            "rejection_details": rejection_details,
        }

    def register_patient_clean(self, name: str, email: str, phone: str, password: str) -> Dict[str, Any]:
        """Validates credentials with RegEx, normalizes phone (+91 format), and hashes password."""
        clean_name = validate_name(name, label="Patient name")
        clean_email = validate_email(email, required=True)
        raw_phone_digits = normalize_phone(phone, hospital=False)
        clean_phone = f"+91{raw_phone_digits}"

        if not password or len(password) < 8:
            raise ValidationError("Password must be at least 8 characters long.")

        password_hash = SecurityManager.hash_password(password)

        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id FROM users WHERE email = ?;", (clean_email,))
            if cur.fetchone():
                raise ValidationError("An account with this email address already exists.")

            username = clean_email.split("@")[0]
            # Ensure unique username
            cur.execute("SELECT id FROM users WHERE username = ?;", (username,))
            if cur.fetchone():
                username = f"{username}_{int(time.time())}"

            cur.execute("""
                INSERT INTO users (username, full_name, email, password_hash, role)
                VALUES (?, ?, ?, ?, 'citizen');
            """, (username, clean_name, clean_email, password_hash))
            user_id = cur.lastrowid

            cur.execute("""
                INSERT INTO audit_log (user_id, action, entity, entity_id)
                VALUES (?, 'REGISTER_PATIENT', 'users', ?);
            """, (user_id, str(user_id)))

            return {
                "ok": True,
                "user_id": user_id,
                "name": clean_name,
                "email": clean_email,
                "phone": clean_phone,
                "role": "patient",
            }

    def book_appointment_clean(self, patient_id: int, hospital_id: int, slot_id: int) -> Dict[str, Any]:
        """Atomic appointment booking with UNIQUE slot lock; bed counts remain untouched."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, role FROM users WHERE id = ?;", (patient_id,))
            u = cur.fetchone()
            if not u:
                raise PermissionDenied("User does not exist.")

            cur.execute("""
                SELECT s.id, s.doctor_id, s.slot_start, s.slot_end, d.hospital_id
                FROM doctor_slots s
                JOIN doctors d ON s.doctor_id = d.id
                WHERE s.id = ? AND d.hospital_id = ?;
            """, (slot_id, hospital_id))
            slot = cur.fetchone()
            if not slot:
                raise ValidationError("The requested appointment slot does not exist for this hospital.")

            cur.execute("""
                SELECT id FROM appointments
                WHERE doctor_id = ? AND time_slot = ? AND status IN ('pending', 'confirmed');
            """, (slot["doctor_id"], slot["slot_start"]))
            if cur.fetchone():
                raise SlotTaken("This appointment slot has already been booked by another patient.")

            cur.execute("""
                INSERT INTO appointments (hospital_id, doctor_id, patient_name, patient_phone,
                                          appointment_date, time_slot, reason, status, user_id)
                VALUES (?, ?, 'Registered Patient', '9999999999',
                        DATE('now', '+1 day'), ?, 'Consultation', 'pending', ?);
            """, (hospital_id, slot["doctor_id"], slot["slot_start"], patient_id))
            token_no = cur.lastrowid

            cur.execute("""
                INSERT INTO audit_log (user_id, action, entity, entity_id)
                VALUES (?, 'BOOK_APPOINTMENT_PENDING', 'appointments', ?);
            """, (patient_id, str(token_no)))

            return {
                "ok": True,
                "token_no": token_no,
                "patient_id": patient_id,
                "hospital_id": hospital_id,
                "slot_id": slot_id,
                "status": "PENDING",
            }

    def staff_update_clean(self, staff_user_id: int, hospital_id: int,
                           bed_updates: Optional[Dict[str, Optional[int]]] = None,
                           confirm_token_no: Optional[int] = None) -> Dict[str, Any]:
        """Only authorized staff can update beds or confirm appointment tokens."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT user_id FROM hospital_staff WHERE user_id = ? AND hospital_id = ?;",
                        (staff_user_id, hospital_id))
            staff_link = cur.fetchone()
            cur.execute("SELECT role, hospital_id FROM users WHERE id = ?;", (staff_user_id,))
            usr = cur.fetchone()
            is_authorized = staff_link or (usr and usr["role"] in ("superadmin", "hospital_admin") and (usr["hospital_id"] == hospital_id or usr["role"] == "superadmin"))
            if not is_authorized:
                raise PermissionDenied("You do not have staff authorization for this hospital.")

            confirmed = False
            if confirm_token_no is not None:
                cur.execute("SELECT id, status FROM appointments WHERE id = ? AND hospital_id = ?;",
                            (confirm_token_no, hospital_id))
                appt = cur.fetchone()
                if not appt:
                    raise ValidationError(f"Token #{confirm_token_no} not found for hospital #{hospital_id}.")
                cur.execute("UPDATE appointments SET status = 'confirmed' WHERE id = ?;", (confirm_token_no,))
                cur.execute("INSERT INTO audit_log (user_id, action, entity, entity_id) VALUES (?, 'CONFIRM_APPOINTMENT', 'appointments', ?);",
                            (staff_user_id, str(confirm_token_no)))
                confirmed = True

            updated_beds = False
            if bed_updates:
                cur.execute("""
                    SELECT icu_total, icu_available, general_total, general_available, oxygen_total, oxygen_available
                    FROM bed_inventory WHERE hospital_id = ?;
                """, (hospital_id,))
                curr = cur.fetchone()
                current_dict = dict(curr) if curr else {
                    "icu_total": None, "icu_available": None,
                    "general_total": None, "general_available": None,
                    "oxygen_total": None, "oxygen_available": None
                }
                new_vals = dict(current_dict)
                for field, val in bed_updates.items():
                    if field not in current_dict:
                        raise ValidationError(f"Unknown bed inventory field: {field}")
                    if val is not None and (not isinstance(val, int) or val < 0):
                        raise ValidationError(f"Field '{field}' must be a non-negative integer or None.")
                    new_vals[field] = val

                for cat in ("icu", "general", "oxygen"):
                    tot = new_vals.get(f"{cat}_total")
                    avail = new_vals.get(f"{cat}_available")
                    if tot is not None and avail is not None and avail > tot:
                        raise ValidationError(f"{cat.upper()} available beds ({avail}) cannot exceed total beds ({tot}).")

                now_str = datetime.now(timezone.utc).isoformat()
                for field, new_val in new_vals.items():
                    old_val = current_dict.get(field)
                    if old_val != new_val:
                        cur.execute("""
                            INSERT INTO bed_update_log (hospital_id, field, old_value, new_value, changed_by, changed_at)
                            VALUES (?, ?, ?, ?, ?, ?);
                        """, (hospital_id, field, str(old_val), str(new_val), staff_user_id, now_str))

                cur.execute("""
                    INSERT INTO bed_inventory (hospital_id, icu_total, icu_available, general_total,
                                               general_available, oxygen_total, oxygen_available, updated_by, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(hospital_id) DO UPDATE SET
                        icu_total = excluded.icu_total, icu_available = excluded.icu_available,
                        general_total = excluded.general_total, general_available = excluded.general_available,
                        oxygen_total = excluded.oxygen_total, oxygen_available = excluded.oxygen_available,
                        updated_by = excluded.updated_by, updated_at = excluded.updated_at;
                """, (hospital_id, new_vals["icu_total"], new_vals["icu_available"],
                      new_vals["general_total"], new_vals["general_available"],
                      new_vals["oxygen_total"], new_vals["oxygen_available"], staff_user_id, now_str))

                cur.execute("UPDATE hospitals SET verification_status = 'STAFF_VERIFIED', last_verified_at = ? WHERE id = ?;",
                            (now_str, hospital_id))
                updated_beds = True

            return {"ok": True, "hospital_id": hospital_id, "token_confirmed": confirmed, "beds_updated": updated_beds}

    def get_patient_appointments_clean(self, viewer_user_id: int, target_patient_id: int) -> List[Dict[str, Any]]:
        """Patients can only read their own appointments; superadmin can view all."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT role FROM users WHERE id = ?;", (viewer_user_id,))
            viewer = cur.fetchone()
            if not viewer:
                raise PermissionDenied("Authentication required.")
            if viewer["role"] != "superadmin" and viewer_user_id != target_patient_id:
                raise PermissionDenied("Access denied: You cannot view another patient's appointment records.")
            cur.execute("""
                SELECT a.id as token_no, a.user_id as patient_id, a.hospital_id, h.name as hospital_name,
                       a.doctor_id, a.time_slot, a.status, a.created_at
                FROM appointments a
                JOIN hospitals h ON a.hospital_id = h.id
                WHERE a.user_id = ?
                ORDER BY a.created_at DESC;
            """, (target_patient_id,))
            return [dict(r) for r in cur.fetchall()]

    def get_hospital_beds_clean(self, hospital_id: int) -> Dict[str, Any]:
        """Returns bed inventory with Stale flag (>24h)."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT hospital_id, icu_total, icu_available, general_total, general_available,
                       oxygen_total, oxygen_available, updated_by, updated_at
                FROM bed_inventory WHERE hospital_id = ?;
            """, (hospital_id,))
            row = cur.fetchone()
            if not row:
                return {"hospital_id": hospital_id, "icu": "Unknown", "general": "Unknown", "oxygen": "Unknown", "is_stale": False}
            d = dict(row)
            updated_at = d.get("updated_at")
            is_stale = False
            if updated_at:
                try:
                    up_dt = datetime.fromisoformat(updated_at)
                    if datetime.now(timezone.utc) - up_dt > timedelta(hours=24):
                        is_stale = True
                except Exception:
                    pass
            d["is_stale"] = is_stale
            return d


# Singleton instance
db = DatabaseManager()
