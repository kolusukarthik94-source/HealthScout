"""Authentication with revocable sessions and current database permissions."""
import re
import secrets
import time
from backend.config import config
from backend.utils.contact_validation import validate_name, validate_email
from backend.utils.security import SecurityManager
from backend.utils.exceptions import AuthenticationError
from backend.app.models.database import db
from backend.app.models.entities import UserRole


class AuthService:
    def authenticate_user(self, username: str, plain_password: str):
        if len(plain_password) > 128 or len(username) > 254:
            return None
        identifier = username.strip()
        user = db.get_user_by_email(identifier) if "@" in identifier else db.get_user_by_username(identifier)
        if not user or not user.is_active or not SecurityManager.verify_password(plain_password, user.password_hash):
            return None
        if not user.password_hash.startswith('scrypt$'):
            db.update_password_hash(user.id, SecurityManager.hash_password(plain_password))
        return user

    def create_session(self, user):
        token = SecurityManager.create_session_token(user.id, user.username, user.role.value)
        db.save_session(SecurityManager.token_digest(token), user.id,
                        int(time.time()) + config.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
        return token

    def verify_session(self, session_token):
        if not session_token:
            return None
        payload = SecurityManager.verify_session_token(session_token)
        if not payload:
            return None
        user = db.get_session_user(SecurityManager.token_digest(session_token), int(time.time()))
        if not user or not user.is_active or user.id != payload['user_id']:
            return None
        return {'user_id':user.id, 'username':user.username, 'full_name':user.full_name,
                'role':user.role.value, 'hospital_id':user.hospital_id}

    def revoke_session(self, token):
        if token:
            db.delete_session(SecurityManager.token_digest(token))

    def register_citizen(self, username, email, password, full_name):
        username = username.strip()
        full_name = validate_name(full_name, "Full name")
        email = validate_email(email)
        if not re.fullmatch(r'[A-Za-z0-9_.-]{3,64}', username):
            raise AuthenticationError('Use 3–64 letters, numbers, periods, underscores or hyphens for your username.')
        if not 12 <= len(password) <= 128:
            raise AuthenticationError('Use a password between 12 and 128 characters.')
        if db.get_user_by_username(username):
            raise AuthenticationError('That username is already registered.')
        return db.create_user(username, email, password, full_name, role=UserRole.CITIZEN)


auth_service = AuthService()
