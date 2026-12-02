import hashlib
import sqlite3
import pytest
from backend.app.models.database import db
from backend.app.services.account_recovery import issue_code, reset_password
from backend.app.services.auth_service import auth_service
from backend.app.services.backup_service import full_backup
from scripts.check_deployment import check


def account():
    u = db.create_user('recovery_patient','recovery@example.test','Original-password-123','Recovery Patient')
    return u, dict(user_id=u.id, username=u.username)


def test_code_is_hashed_one_use_and_revokes_all_sessions():
    u, actor = account()
    session = auth_service.create_session(u)
    code = issue_code(actor, 'Original-password-123')
    with db.get_connection() as conn:
        assert conn.execute('SELECT code_hash FROM recovery_codes WHERE user_id=?',(u.id,)).fetchone()[0] == hashlib.sha256(code.encode()).hexdigest()
    reset_password(u.username,code,'Replacement-password-123','Replacement-password-123')
    assert auth_service.verify_session(session) is None
    assert auth_service.authenticate_user(u.username,'Original-password-123') is None
    assert auth_service.authenticate_user(u.username,'Replacement-password-123')
    with pytest.raises(ValueError):
        reset_password(u.username,code,'Another-password-123','Another-password-123')


def test_rotation_wrong_password_mismatch_and_inactive_account():
    u, actor = account()
    with pytest.raises(ValueError): issue_code(actor,'wrong')
    old = issue_code(actor,'Original-password-123')
    code = issue_code(actor,'Original-password-123')
    for bad_code in [old,'invalid-code'*4]:
        with pytest.raises(ValueError): reset_password(u.username,bad_code,'Replacement-password-123','Replacement-password-123')
    with pytest.raises(ValueError): reset_password(u.username,code,'Replacement-password-123','mismatch')
    with db.get_connection() as conn: conn.execute('UPDATE users SET is_active=0 WHERE id=?',(u.id,))
    with pytest.raises(ValueError): reset_password(u.username,code,'Replacement-password-123','Replacement-password-123')


def test_backup_excludes_recovery_codes(tmp_path):
    u, actor=account()
    issue_code(actor,'Original-password-123')
    backup=tmp_path/'snapshot.db'
    backup.write_bytes(full_backup())
    with sqlite3.connect(backup) as conn:
        assert conn.execute('SELECT COUNT(*) FROM recovery_codes').fetchone()[0] == 0


def test_recovery_pages_and_access(client):
    assert client.get('/account',follow_redirects=False).status_code == 303
    assert client.get('/recover-account').status_code == 200
    u,actor=account()
    client.post('/login',data={'username':u.username,'password':'Original-password-123'})
    response=client.post('/account/recovery-code',data={'password':'Original-password-123'})
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert 'Save this code' in response.text
    assert 'Original-password-123' not in response.text
    assert client.post('/account/recovery-code',data={'password':'Original-password-123'},headers={'origin':'https://evil.example'}).status_code == 403
    assert 'savedRecoveryCode' not in client.get('/account').text


def test_preflight_flags_unsafe_settings_without_exposing_secret(tmp_path):
    config=tmp_path/'env'
    config.write_text('DEMO_MODE=true\nSECRET_KEY=example-secret\nPUBLIC_BASE_URL=http://localhost:8000\n')
    checks=check(config)
    assert sum(status=='FAIL' for status,_ in checks)>=4
    assert 'example-secret' not in str(checks)
    config.write_text('DEMO_MODE=false\nDEBUG=false\nCOOKIE_SECURE=true\nSECRET_KEY='+('x'*40)+'\nPUBLIC_BASE_URL=https://health.example\n')
    assert not any(status=='FAIL' for status,_ in check(config))


def test_code_cannot_reset_another_account_and_only_one_reset_wins():
    from concurrent.futures import ThreadPoolExecutor
    u, actor=account()
    db.create_user('other_recovery','other-recovery@example.test','Original-password-123','Other Patient')
    code=issue_code(actor,'Original-password-123')
    with pytest.raises(ValueError):
        reset_password('other_recovery',code,'Replacement-password-123','Replacement-password-123')
    def attempt(_):
        try:
            reset_password(u.username,code,'Replacement-password-123','Replacement-password-123')
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(attempt,range(2))) == 1


def test_restore_clears_existing_recovery_codes(tmp_path):
    from backend.app.services.backup_service import restore_backup
    u, actor=account()
    snapshot=full_backup()
    issue_code(actor,'Original-password-123')
    restore_backup(snapshot,db.get_user_by_username('admin').id)
    with db.get_connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM recovery_codes').fetchone()[0] == 0
