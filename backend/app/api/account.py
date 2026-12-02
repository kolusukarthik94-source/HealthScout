from fastapi import APIRouter, Request, Form
from backend.app.services.access import require_user
from backend.app.services.account_recovery import issue_code, reset_password
from backend.app.models.database import db
from backend.config import config

account_router = APIRouter()


def page(request, name, **context):
    from backend.main import render
    return render(request, name, **context)


@account_router.get('/account')
def account_page(request: Request):
    user = require_user(request)
    with db.get_connection() as conn:
        enabled = bool(conn.execute('SELECT 1 FROM recovery_codes WHERE user_id=?', (user['user_id'],)).fetchone())
    return page(request, 'account.html', active_page='account', enabled=enabled, code=None, error=None)


@account_router.post('/account/recovery-code')
def recovery_code(request: Request, password: str = Form(..., max_length=128)):
    user = require_user(request)
    try:
        code = issue_code(user, password)
    except ValueError as exc:
        return page(request, 'account.html', active_page='account', enabled=None, code=None, error=str(exc), status_code=400)
    return page(request, 'account.html', active_page='account', enabled=True, code=code, error=None)


@account_router.get('/recover-account')
def recovery_page(request: Request):
    return page(request, 'recover_account.html', error=None, complete=False)


@account_router.post('/recover-account')
def recover_account(request: Request, username: str = Form(..., max_length=64),
                    code: str = Form(..., max_length=128), password: str = Form(..., max_length=128),
                    confirmation: str = Form(..., max_length=128)):
    try:
        reset_password(username, code, password, confirmation)
    except ValueError as exc:
        return page(request, 'recover_account.html', error=str(exc), complete=False, status_code=400)
    response = page(request, 'recover_account.html', error=None, complete=True)
    response.delete_cookie(config.SESSION_COOKIE_NAME)
    return response
