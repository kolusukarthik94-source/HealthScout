"""Password hashing and versioned, signed session identifiers."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from backend.config import config


class SecurityManager:
    SECRET_KEY = config.SECRET_KEY.encode('utf-8')
    SCRYPT_N = 32768
    SCRYPT_R = 8
    SCRYPT_P = 3

    @classmethod
    def hash_password(cls, password: str) -> str:
        salt = secrets.token_hex(16)
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                                n=cls.SCRYPT_N, r=cls.SCRYPT_R, p=cls.SCRYPT_P,
                                maxmem=128 * 1024 * 1024).hex()
        return f'scrypt${cls.SCRYPT_N}${cls.SCRYPT_R}${cls.SCRYPT_P}${salt}${digest}'

    @classmethod
    def verify_password(cls, password: str, stored: str) -> bool:
        try:
            if stored.startswith('scrypt$'):
                _, n, r, p, salt, expected = stored.split('$')
                # Refuse unbounded costs in malformed database records.
                if (int(n), int(r), int(p)) != (cls.SCRYPT_N, cls.SCRYPT_R, cls.SCRYPT_P):
                    return False
                actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                                        n=int(n), r=int(r), p=int(p), maxmem=128*1024*1024).hex()
            else:
                # Read legacy hashes solely for migration on a successful login.
                salt, expected = stored.split('$', 1)
                actual = hashlib.sha256((salt + password).encode()).hexdigest()
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError, AttributeError):
            return False

    @classmethod
    def create_session_token(cls, user_id: int, username: str, role: str) -> str:
        payload = {'user_id': user_id, 'username': username, 'role': role,
                   'issued_at': int(time.time()), 'nonce': secrets.token_urlsafe(24)}
        encoded = base64.urlsafe_b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode().rstrip('=')
        signed = f'v2.{encoded}'
        signature = hmac.new(cls.SECRET_KEY, signed.encode(), hashlib.sha256).hexdigest()
        return f'{signed}.{signature}'

    @classmethod
    def verify_session_token(cls, token: str):
        try:
            version, encoded, signature = token.split('.')
            if version != 'v2' or len(token) > 2048:
                return None
            expected = hmac.new(cls.SECRET_KEY, f'{version}.{encoded}'.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, signature):
                return None
            payload = json.loads(base64.urlsafe_b64decode(encoded + '=' * (-len(encoded) % 4)))
            age = time.time() - int(payload['issued_at'])
            if age < -30 or age > config.ACCESS_TOKEN_EXPIRE_MINUTES * 60:
                return None
            if not isinstance(payload['user_id'], int) or payload['user_id'] <= 0:
                return None
            return payload
        except (ValueError, TypeError, KeyError, UnicodeDecodeError):
            return None

    @staticmethod
    def token_digest(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()
