from datetime import datetime, time
from fastapi import HTTPException, Header
from core.config import settings

def require_internal_key(x_api_key: str = Header(...)):
    if x_api_key != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return True
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from models.user import User
from models.enums import UserRole, Gender
from constants.study_programs import STUDY_PROGRAMS, normalize_study_program

def _clean(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None

def _normalize_email(value):
    cleaned = _clean(value)
    return cleaned.lower() if cleaned else None

def _bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"1", "true", "yes", "on"}

def _parse_datetime(value, field_name):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Format datetime untuk {field_name} tidak valid.") from error

def _parse_date(value, field_name):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Format date untuk {field_name} tidak valid.") from error

def _parse_time(value, field_name):
    if not value:
        return None
    try:
        raw_value = str(value)
        if "T" in raw_value:
            parsed = datetime.fromisoformat(raw_value).time()
        else:
            parsed = time.fromisoformat(raw_value)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Format time untuk {field_name} tidak valid.") from error
    return parsed.replace(microsecond=0)

def _parse_enum(enum_class, value, field_name):
    cleaned = _clean(value)
    if cleaned is None:
        return None
    try:
        return enum_class(cleaned)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=f"Nilai {field_name} tidak valid.") from error

def _save(session: Session, conflict_message: str):
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        # Return raw error for debugging
        raw_msg = str(error.orig) if hasattr(error, "orig") else str(error)
        raise HTTPException(status_code=409, detail=f"{conflict_message} Details: {raw_msg}") from error

def _get_or_404(session: Session, model, item_id: str, label: str):
    item = session.get(model, item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"{label} tidak ditemukan.")
    return item

def _ensure_required(data, field_names):
    missing = [field for field in field_names if not _clean(data.get(field))]
    if missing:
        joined = ", ".join(missing)
        raise HTTPException(status_code=400, detail=f"Field berikut wajib diisi: {joined}.")

def _normalize_study_program_input(data, field_name="study_program"):
    value = normalize_study_program(data.get(field_name))
    if not value:
        raise HTTPException(
            status_code=400,
            detail=f"Program studi tidak valid. Pilihan tersedia: {', '.join(STUDY_PROGRAMS)}.",
        )
    return value

def _build_user_payload(data, username_key, role: UserRole):
    username = _clean(data.get(username_key) or data.get("username"))
    full_name = _clean(data.get("full_name"))
    email = _normalize_email(data.get("email"))
    phone = _clean(data.get("phone"))

    if not username:
        raise HTTPException(status_code=400, detail=f"Field {username_key} wajib diisi.")
    if not full_name:
        raise HTTPException(status_code=400, detail="Field full_name wajib diisi.")

    user = User(
        username=username,
        full_name=full_name,
        email=email,
        phone=phone,
        gender=_parse_enum(Gender, data.get("gender"), "gender") if data.get("gender") else None,
        role=role,
        is_active=True,
    )
    user.set_password("usmjaya")
    return user

def _raise_user_conflict(session: Session, username, email, ignore_username=None):
    if username:
        existing_username = session.query(User).filter(User.username == username).first()
        if existing_username and str(existing_username.username) != str(ignore_username):
            raise HTTPException(status_code=409, detail=f"Conflict: Username/NIM/NIDN/NIP '{username}' sudah digunakan oleh user lain.")

    if email:
        existing_email = session.query(User).filter(User.email == email).first()
        if existing_email and str(existing_email.username) != str(ignore_username):
            raise HTTPException(status_code=409, detail=f"Conflict: Email '{email}' sudah digunakan oleh user lain.")

def _raise_profile_conflict(
    session: Session,
    model,
    unique_field: str | None,
    unique_value,
    label: str,
    ignore_profile_id=None,
):
    if not unique_field or unique_value is None:
        return

    existing_profile = session.query(model).filter(getattr(model, unique_field) == unique_value).first()
    if existing_profile and str(existing_profile.id) != str(ignore_profile_id):
        raise HTTPException(status_code=409, detail=f"Conflict: {label} dengan {unique_field} '{unique_value}' sudah digunakan oleh profil lain.")

def _update_linked_user(user: User, data, username_key=None):
    if username_key and username_key in data:
        user.username = _clean(data.get(username_key)) or user.username
    if "username" in data and not username_key:
        user.username = _clean(data.get("username")) or user.username
    if "full_name" in data:
        user.full_name = _clean(data.get("full_name")) or user.full_name
    if "email" in data:
        normalized_email = _normalize_email(data.get("email"))
        if normalized_email:
            user.email = normalized_email
    if "phone" in data:
        user.phone = _clean(data.get("phone"))
    if "gender" in data:
        user.gender = _parse_enum(Gender, data.get("gender"), "gender") if data.get("gender") else None

