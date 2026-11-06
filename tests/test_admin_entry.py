"""Dedicated staff entry must preserve server-side role and hospital boundaries."""
import pytest
from bs4 import BeautifulSoup
from backend.app.models.database import db
from backend.app.models.entities import UserRole
from backend.config import config


def test_anonymous_admin_redirects_to_dedicated_sign_in(client):
    response = client.get('/admin', follow_redirects=False)
    assert response.status_code == 303
    assert response.headers['location'].startswith('/admin/login')
    page = BeautifulSoup(client.get('/admin/login').text, 'html.parser')
    assert page.select_one('form[action="/admin/login"]')
    assert not page.select('form[data-main-search]')
    assert not page.select('.mobile-bottom-bar')


def test_citizen_credentials_cannot_create_staff_session(client):
    response = client.post('/admin/login', data={
        'username': 'patient1', 'password': 'citizen123', 'role': 'superadmin',
    }, follow_redirects=False)
    assert response.status_code == 403
    assert config.SESSION_COOKIE_NAME not in client.cookies
    assert db.get_user_by_username('patient1').role == UserRole.CITIZEN


@pytest.mark.parametrize('role', [UserRole.HOSPITAL_ADMIN, UserRole.BED_OPERATOR, UserRole.RECEPTIONIST])
def test_staff_sign_in_keeps_assigned_hospital_and_role(client, role):
    db.create_user('portal_staff', 'portal@example.invalid', 'Synthetic-password-123',
                   'Synthetic Staff', role=role, hospital_id=1)
    response = client.post('/admin/login', data={'username':'portal_staff','password':'Synthetic-password-123'}, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/admin'
    assert client.get('/admin?hospital_id=1').status_code == 200
    assert client.get('/admin?hospital_id=2').status_code == 403
    assert client.get('/settings').status_code == 403
    disallowed = 'appointments' if role == UserRole.BED_OPERATOR else 'beds' if role == UserRole.RECEPTIONIST else None
    if disallowed:
        assert client.get('/admin?hospital_id=1&tab='+disallowed).status_code == 403


def test_superadmin_entry_and_existing_session_redirect(client):
    response = client.post('/admin/login', data={'username':'admin','password':'admin123'}, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/admin'
    assert client.get('/settings').status_code == 200
    assert client.get('/admin/login', follow_redirects=False).headers['location'] == '/admin'


def test_unassigned_and_inactive_accounts_cannot_use_staff_entry(client):
    user = db.create_user('unassigned', 'unassigned@example.invalid', 'Synthetic-password-123',
                          'Unassigned Staff', role=UserRole.HOSPITAL_ADMIN)
    credentials = {'username':'unassigned','password':'Synthetic-password-123'}
    assert client.post('/admin/login', data=credentials).status_code == 403
    with db.get_connection() as conn:
        conn.execute('UPDATE users SET hospital_id=1,is_active=0 WHERE id=?', (user.id,))
    assert client.post('/admin/login', data=credentials).status_code == 401
    assert config.SESSION_COOKIE_NAME not in client.cookies
