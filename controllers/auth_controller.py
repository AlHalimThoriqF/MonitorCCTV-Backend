from fastapi import HTTPException
from sqlalchemy.orm import Session

from models.user import User
from services.auth_service import authenticate_user, create_access_token


def login_action(data: dict, session: Session):
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        raise HTTPException(status_code=400, detail="Username dan password wajib diisi.")

    user = authenticate_user(session, username, password)
    if not user:
        raise HTTPException(status_code=401, detail="Username atau password salah.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Akun tidak aktif.")

    # Check verification status (Bypass for admin)
    if not user.role or user.role.value != "admin":
        if not user.is_face_verified:
            return {
                "message": "Membutuhkan verifikasi wajah.",
                "require_face_verification": True,
                "token": create_access_token(user),
                "user": user,
            }

    return {
        "message": "Login berhasil.",
        "token": create_access_token(user),
        "user": user,
    }


def me_action(current_user: User):
    return {"user": current_user}

