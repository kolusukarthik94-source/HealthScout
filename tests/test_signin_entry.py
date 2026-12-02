"""The launch page selects an account portal, then opens the right destination."""
from bs4 import BeautifulSoup
from backend.app.models.database import db
from backend.config import config


def test_fresh_launch_redirects_to_sign_in_not_home(client):
    response = client.get('/', follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/login'
    page = BeautifulSoup(client.get('/').text, 'html.parser')
    assert page.select_one('form[action="/login"]')
    assert not page.select('.discovery-hero, form[data-main-search], .mobile-bottom-bar')
    assert page.select_one('.auth-role-switch a[aria-current=page]')['href'] == '/login'
    assert {a['href'] for a in page.select('.auth-role-switch a')} == {'/login', '/admin/login'}


def test_patient_sign_in_opens_home_and_preserves_session(client):
    response = client.post('/login', data={'username':'patient1','password':'citizen123'}, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/'
    home = BeautifulSoup(client.get('/').text, 'html.parser')
    assert home.select_one('.discovery-hero')
    assert home.select_one('form[data-main-search]')
    assert client.get('/login', follow_redirects=False).headers['location'] == '/'
    client.post('/logout')
    assert client.get('/', follow_redirects=False).headers['location'] == '/login'


def test_staff_tab_is_selected_and_citizen_still_cannot_enter(client):
    page = BeautifulSoup(client.get('/admin/login').text, 'html.parser')
    assert page.select_one('.auth-role-switch a[aria-current=page]')['href'] == '/admin/login'
    assert page.select_one('form[action="/admin/login"]')
    response = client.post('/admin/login',data={'username':'patient1','password':'citizen123'})
    assert response.status_code == 403
    assert config.SESSION_COOKIE_NAME not in client.cookies
    assert BeautifulSoup(response.text, 'html.parser').select_one('.auth-role-switch a[aria-current=page]')['href'] == '/admin/login'


def test_staff_sign_in_keeps_workspace_destination(client):
    response = client.post('/admin/login', data={'username':'admin','password':'admin123'}, follow_redirects=False)
    assert response.headers['location'] == '/admin'
    assert client.get('/login', follow_redirects=False).headers['location'] == '/admin'


def test_patient_registration_opens_home_without_staff_privileges(client):
    response = client.post('/register',data={'username':'new_patient','email':'new@example.invalid',
        'password':'Synthetic-password-123','full_name':'Synthetic Patient'},follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/'
    assert db.get_user_by_username('new_patient').role.value == 'citizen'
    assert client.get('/admin').status_code == 403
    assert 'discovery-hero' in client.get('/').text


def test_invalid_patient_credentials_keep_entry_screen(client):
    response = client.post('/login',data={'username':'patient1','password':'wrong'})
    assert response.status_code == 401
    page = BeautifulSoup(response.text, 'html.parser')
    assert page.select_one('[role=alert]')
    assert page.select_one('form[action="/login"]')
    assert config.SESSION_COOKIE_NAME not in client.cookies


def test_emergency_discovery_remains_accessible_without_account(client):
    assert client.get('/emergency').status_code == 200
    assert client.get('/health').json() == {'status':'ok'}
