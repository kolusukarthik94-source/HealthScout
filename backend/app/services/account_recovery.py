"""Single-use recovery codes. Only token digests are stored; reset revokes sessions."""
import hashlib
import secrets
from backend.app.models.database import db
from backend.app.services.auth_service import auth_service
from backend.utils.security import SecurityManager


def issue_code(user, password):
    account = auth_service.authenticate_user(user['username'], password)
    if not account or account.id != user['user_id']:
        raise ValueError('Your current password is incorrect.')
    code = secrets.token_urlsafe(32)
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        current = conn.execute('SELECT password_hash,is_active FROM users WHERE id=?', (account.id,)).fetchone()
        if not current or not current['is_active'] or current['password_hash'] != account.password_hash:
            raise ValueError('Your account changed. Sign in again before continuing.')
        conn.execute('INSERT OR REPLACE INTO recovery_codes(user_id,code_hash) VALUES (?,?)',
                     (account.id, hashlib.sha256(code.encode()).hexdigest()))
    return code


def reset_password(username, code, password, confirmation):
    if not 12 <= len(password) <= 128:
        raise ValueError('Use a password between 12 and 128 characters.')
    if password != confirmation:
        raise ValueError('The new passwords do not match.')
    if not 20 <= len(code.strip()) <= 128 or len(username) > 64:
        raise ValueError('The username or recovery code is invalid or has already been used.')
    digest = hashlib.sha256(code.strip().encode()).hexdigest()
    with db.get_connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('''SELECT u.id FROM users u JOIN recovery_codes r ON r.user_id=u.id
            WHERE u.username=? AND r.code_hash=? AND u.is_active=1''', (username.strip(), digest)).fetchone()
        if not row:
            raise ValueError('The username or recovery code is invalid or has already been used.')
        conn.execute('UPDATE users SET password_hash=? WHERE id=?', (SecurityManager.hash_password(password), row['id']))
        conn.execute('DELETE FROM recovery_codes WHERE user_id=?', (row['id'],))
        conn.execute('DELETE FROM sessions WHERE user_id=?', (row['id'],))
