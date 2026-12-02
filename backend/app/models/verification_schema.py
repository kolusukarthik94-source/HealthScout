"""Additive onboarding schema; existing directory and user records are untouched."""

def migrate(conn):
    for statement in (
        '''CREATE TABLE IF NOT EXISTS hospital_verifications (
            hospital_id INTEGER PRIMARY KEY REFERENCES hospitals(id) ON DELETE CASCADE,
            registration_number TEXT NOT NULL, source_url TEXT NOT NULL,
            authority_reference TEXT NOT NULL, reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''',
        '''CREATE TABLE IF NOT EXISTS staff_roster (
            id INTEGER PRIMARY KEY, hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
            employee_id TEXT NOT NULL, full_name TEXT NOT NULL, email TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('receptionist','bed_operator')),
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
            user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
            uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(hospital_id,employee_id), UNIQUE(hospital_id,email))''',
        '''CREATE TABLE IF NOT EXISTS staff_otps (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            roster_id INTEGER NOT NULL REFERENCES staff_roster(id) ON DELETE CASCADE,
            digest TEXT NOT NULL, expires_at INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0)''',
        '''CREATE TABLE IF NOT EXISTS staff_otp_requests (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            roster_id INTEGER NOT NULL REFERENCES staff_roster(id) ON DELETE CASCADE,
            sent_at INTEGER NOT NULL)''',
        'CREATE INDEX IF NOT EXISTS staff_otp_request_time ON staff_otp_requests(sent_at)',
    ):
        conn.execute(statement)
