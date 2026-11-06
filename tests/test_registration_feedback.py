from backend.app.models.database import db


def details():
    return dict(full_name='Test Person', username='new_patient',
                email='fresh@example.test', password='Synthetic-secret-123')


def test_new_account_can_register_and_sign_in(client):
    data = details()
    response = client.post('/register', data=data, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers['location'] == '/'
    user = db.get_user_by_username(data['username'])
    assert user and user.email == data['email']
    assert 'Signed in as new_patient' in client.get('/account').text
    for identifier in (data['username'], data['email']):
        assert client.post('/logout', follow_redirects=False).status_code == 303
        assert client.get('/account', follow_redirects=False).status_code == 303
        response = client.post('/login', data={'username': identifier, 'password': data['password']}, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers['location'] == '/'
        assert 'Signed in as new_patient' in client.get('/account').text


def test_duplicate_email_keeps_details_but_never_password(client):
    data = details()
    assert client.post('/register', data=data, follow_redirects=False).status_code == 303
    client.cookies.clear()
    data['username'] = 'another_patient'
    data['intent'] = 'hospital'
    response = client.post('/register', data=data)
    assert response.status_code == 400
    assert 'An account with this email already exists.' in response.text
    assert 'value="another_patient"' in response.text
    assert 'value="fresh@example.test"' in response.text
    assert 'value="Test Person"' in response.text
    assert 'value="hospital"' in response.text
    assert data['password'] not in response.text
    assert db.get_user_by_username('another_patient') is None


def test_duplicate_username_and_escaped_values(client):
    data = details()
    client.post('/register', data=data, follow_redirects=False)
    client.cookies.clear()
    data['email'] = 'different@example.test'
    response = client.post('/register', data=data)
    assert response.status_code == 400
    assert 'That username is already registered.' in response.text
    data['full_name'] = '<script>alert(1)</script>'
    response = client.post('/register', data=data)
    assert response.status_code == 400
    assert 'value="<script>' not in response.text
    assert '&lt;script&gt;' in response.text


def test_email_login_and_wrong_password(client):
    data = details()
    assert client.post('/register', data=data, follow_redirects=False).status_code == 303
    client.cookies.clear()
    response = client.post('/login', data={'username': ' FRESH@EXAMPLE.TEST ', 'password': data['password']}, follow_redirects=False)
    assert response.status_code == 303
    client.cookies.clear()
    response = client.post('/login', data={'username': data['email'], 'password': 'Wrong-password-123'})
    assert response.status_code == 401
    assert 'value="fresh@example.test"' in response.text
    assert 'Wrong-password-123' not in response.text


def test_register_resubmission_with_session_does_not_create_duplicate(client):
    data = details()
    assert client.post('/register', data=data, follow_redirects=False).status_code == 303
    assert client.post('/register', data=data, follow_redirects=False).status_code == 303


def test_email_login_does_not_grant_staff_access(client):
    data = details()
    client.post('/register', data=data, follow_redirects=False)
    client.cookies.clear()
    response = client.post('/admin/login', data={'username': data['email'], 'password': data['password']})
    assert response.status_code == 403


def test_ambiguous_email_is_not_authenticated(client):
    from backend.app.services.auth_service import auth_service
    data = details()
    client.post('/register', data=data, follow_redirects=False)
    db.create_user('legacy_case', 'FRESH@EXAMPLE.TEST', data['password'], 'Legacy Person')
    assert auth_service.authenticate_user(data['email'], data['password']) is None
    assert auth_service.authenticate_user(data['username'], data['password']) is not None
