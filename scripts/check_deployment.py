"""Read-only deployment checks. Does not print secrets or change configuration."""
import argparse
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit


def check(env_file, database=None):
    values = {}
    path = Path(env_file)
    if not path.is_file():
        return [('FAIL', 'Configuration file does not exist.')]
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            values[key.strip()] = value.strip().strip('\"\'')
    true = {'true', '1', 'yes'}
    results = []
    def result(ok, message):
        results.append(('PASS' if ok else 'FAIL', message))
    result(values.get('DEMO_MODE', 'true').lower() not in true, 'Demo mode is disabled.')
    result(values.get('DEBUG', 'false').lower() not in true, 'Debug mode is disabled.')
    result(values.get('COOKIE_SECURE', 'false').lower() in true, 'Session cookies require HTTPS.')
    origin = urlsplit(values.get('PUBLIC_BASE_URL', ''))
    result(origin.scheme == 'https' and bool(origin.hostname) and not origin.username and not origin.password,
           'Public application origin uses HTTPS.')
    secret = values.get('SECRET_KEY', '')
    result(len(secret) >= 32 and not secret.lower().startswith(('healthscout-', 'change-this', 'replace-', 'example')),
           'A non-placeholder session secret is configured (randomness must be verified separately).')
    if database:
        db_path = Path(database).resolve()
        try:
            with sqlite3.connect(db_path.as_uri() + '?mode=ro', uri=True) as conn:
                result(conn.execute('PRAGMA quick_check').fetchone()[0] == 'ok', 'Database integrity check.')
                result(not conn.execute("SELECT 1 FROM bed_status WHERE data_source='demo' LIMIT 1").fetchone(), 'No demo bed reports remain.')
                result(bool(conn.execute("SELECT 1 FROM users WHERE role='superadmin' AND is_active=1 LIMIT 1").fetchone()), 'An active platform administrator exists.')
        except sqlite3.Error:
            results.append(('FAIL', 'Database is missing, unreadable, or not a supported HealthScout database.'))
    else:
        results.append(('WARN', 'Database not checked; pass --database with its path.'))
    results.append(('WARN', 'Confirm HTTPS reachability, reverse-proxy rate limits, encrypted backup storage, and a successful restore drill before public use.'))
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', default='.env')
    parser.add_argument('--database')
    args = parser.parse_args()
    checks = check(args.env_file, args.database)
    for status, message in checks:
        print(f'{status}: {message}')
    raise SystemExit(1 if any(status == 'FAIL' for status, _ in checks) else 0)
