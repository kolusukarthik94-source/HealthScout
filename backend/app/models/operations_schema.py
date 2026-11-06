"""Additive operations migrations; no patient or account records are replaced."""
import time
from backend.config import config


def migrate(conn):
    additions = {
        'users': {'is_active': 'INTEGER NOT NULL DEFAULT 1'},
        'doctors': {'is_active': 'INTEGER NOT NULL DEFAULT 1', 'schedule_json': 'TEXT'},
        'appointments': {'expires_at': 'INTEGER'},
        'bed_status': {f'{state}_{kind}_beds': 'INTEGER NOT NULL DEFAULT 0'
                       for state in ('cleaning', 'maintenance') for kind in ('icu', 'general')},
    }
    conn.execute('CREATE TABLE IF NOT EXISTS recovery_codes (user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, code_hash TEXT NOT NULL UNIQUE)')
    added_expiry = False
    for table, columns in additions.items():
        existing = {row[1] for row in conn.execute(f'PRAGMA table_info({table})')}
        for column, definition in columns.items():
            if column not in existing:
                conn.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
                added_expiry |= table == 'appointments' and column == 'expires_at'
    # Existing pending requests get one full grace period when first upgraded.
    if added_expiry:
        conn.execute("UPDATE appointments SET expires_at=? WHERE status='pending'",
                     (int(time.time()) + config.PENDING_BOOKING_MINUTES * 60,))
    conn.execute('''CREATE TABLE IF NOT EXISTS doctor_leave (
        doctor_id INTEGER NOT NULL REFERENCES doctors(id), day TEXT NOT NULL,
        PRIMARY KEY(doctor_id,day))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
        appointment_id INTEGER NOT NULL REFERENCES appointments(id), event TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, read_at TEXT,
        UNIQUE(user_id,appointment_id,event))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS operations_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, hospital_id INTEGER REFERENCES hospitals(id),
        actor_user_id INTEGER REFERENCES users(id), action TEXT NOT NULL,
        details TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id,id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_pending_expiry ON appointments(status,expires_at)')
    for event in ('INSERT','UPDATE'):
        conn.execute(f'''CREATE TRIGGER IF NOT EXISTS bed_lifecycle_{event.lower()}
            BEFORE {event} ON bed_status WHEN
            NEW.cleaning_icu_beds < 0 OR NEW.cleaning_general_beds < 0 OR
            NEW.maintenance_icu_beds < 0 OR NEW.maintenance_general_beds < 0 OR
            NEW.available_icu_beds + NEW.cleaning_icu_beds + NEW.maintenance_icu_beds > NEW.total_icu_beds OR
            NEW.available_general_beds + NEW.cleaning_general_beds + NEW.maintenance_general_beds > NEW.total_general_beds
            BEGIN SELECT RAISE(ABORT, 'Bed categories exceed capacity'); END''')
