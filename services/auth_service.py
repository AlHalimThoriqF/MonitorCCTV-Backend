import base64
import binascii
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from config import Config
from extensions import SessionLocal, db
from models.enums import UserRole
from models.user import User


def _b64url_encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("utf-8")


def _b64url_decode(value):
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8"))


def create_access_token(user: User):
    now = datetime.now(timezone.utc)
    exp = now + timedelta(seconds=Config.JWT_EXPIRES_IN_SECONDS)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user.username,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value if user.role else None,
        "version": user.token_version,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    header_segment = _b64url_encode(
        json.dumps(header, separators=(",", ":")).encode("utf-8")
    )
    payload_segment = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header_segment}.{payload_segment}".encode("utf-8")
    signature = hmac.new(
        Config.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header_segment}.{payload_segment}.{_b64url_encode(signature)}"


def decode_jwt(token):
    try:
        header_segment, payload_segment, signature_segment = token.split(".")
    except ValueError as error:
        raise ValueError("Format token tidak valid.") from error

    signing_input = f"{header_segment}.{payload_segment}".encode("utf-8")
    expected_signature = hmac.new(
        Config.SECRET_KEY.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()

    try:
        provided_signature = _b64url_decode(signature_segment)
        payload = json.loads(_b64url_decode(payload_segment).decode("utf-8"))
    except (binascii.Error, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("Payload token tidak valid.") from error

    if not hmac.compare_digest(expected_signature, provided_signature):
        raise ValueError("Signature token tidak valid.")

    exp = payload.get("exp")
    if not exp or datetime.now(timezone.utc).timestamp() > exp:
        raise ValueError("Token sudah kedaluwarsa.")

    return payload



def ensure_default_admin():
    session = SessionLocal()
    existing_admin = session.query(User).filter_by(email=Config.ADMIN_EMAIL).first()
    if existing_admin:
        changed = False
        if not existing_admin.password_hash:
            existing_admin.set_password(Config.ADMIN_PASSWORD)
            changed = True
        if existing_admin.role != UserRole.admin:
            existing_admin.role = UserRole.admin
            changed = True
        if changed:
            session.commit()
        session.close()
        return

    admin = User(
        username=Config.ADMIN_NIP_NIM,
        full_name=Config.ADMIN_NAME,
        email=Config.ADMIN_EMAIL,
        phone=Config.ADMIN_PHONE,
        role=UserRole.admin,
        is_active=True,
    )
    admin.set_password(Config.ADMIN_PASSWORD)
    session.add(admin)
    session.commit()
    session.close()


def authenticate_user(session: Session, username: str, password: str) -> User | None:
    user = session.query(User).filter(User.username == username).first()
    if not user or not user.check_password(password):
        return None
    return user

