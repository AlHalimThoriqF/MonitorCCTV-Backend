import base64
import os
import time
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.enums import UserRole
from models.user import User


def _normalize_email(value):
    return (value or "").strip().lower()


def _normalize_optional(value):
    cleaned = (value or "").strip()
    return cleaned or None


def _validate_role(role_value):
    try:
        return UserRole(role_value)
    except ValueError:
        return None


def list_users_action(
    session: Session, include_inactive: bool = True, search: str = None
):
    query = session.query(User).order_by(User.created_at.desc())

    if search:
        search_term = f"%{search.strip()}%"
        query = query.filter(
            (User.full_name.ilike(search_term))
            | (User.username.ilike(search_term))
            | (User.email.ilike(search_term))
        )

    if not include_inactive:
        query = query.filter_by(is_active=True)

    return {"users": query.all()}


def get_user_action(username: str, session: Session):
    user = session.get(User, username)
    if not user:
        raise HTTPException(status_code=404, detail="User tidak ditemukan.")
    return {"user": user}


def update_user_action(username: str, data: dict, session: Session):
    user = session.get(User, username)
    if not user:
        raise HTTPException(status_code=404, detail="User tidak ditemukan.")

    should_invalidate_sessions = False

    if "username" in data:
        new_username = _normalize_optional(data.get("username"))
        if new_username and new_username != user.username:
            user.username = new_username
            should_invalidate_sessions = True
            
    if "full_name" in data:
        user.full_name = _normalize_optional(data.get("full_name")) or user.full_name
    if "email" in data:
        normalized_email = _normalize_email(data.get("email"))
        if normalized_email:
            user.email = normalized_email
    if "phone" in data:
        user.phone = _normalize_optional(data.get("phone"))
        
    if "is_active" in data:
        new_active = bool(data.get("is_active"))
        if new_active != user.is_active:
            user.is_active = new_active
            should_invalidate_sessions = True
            
    if "role" in data:
        role = _validate_role(data.get("role"))
        if not role:
            raise HTTPException(status_code=400, detail="Role user tidak valid.")
        if role != user.role:
            user.role = role
            should_invalidate_sessions = True

    new_password = data.get("password") or ""
    if new_password.strip():
        if len(new_password) < 8:
            raise HTTPException(status_code=400, detail="Password minimal 8 karakter.")
        user.set_password(new_password)
        should_invalidate_sessions = True

    if should_invalidate_sessions:
        user.token_version += 1

    # Update Staff Academic Profile fields if user is a lecturer
    if user.staff_academic_profile:
        if "telegram_id" in data:
            user.staff_academic_profile.telegram_id = data["telegram_id"]
        if "whatsapp_number" in data:
            user.staff_academic_profile.whatsapp_number = data["whatsapp_number"]

    # Handle Profile Photo Upload
    photo_data = data.get("photo")
    if photo_data and photo_data.startswith("data:image"):
        try:
            # Ensure absolute path based on project root
            # user_controller is in Backend/controllers/
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            upload_dir = os.path.join(base_dir, "uploads", "profiles")
            os.makedirs(upload_dir, exist_ok=True)

            # Decode base64
            header, imgstr = photo_data.split(';base64,')
            ext = header.split('/')[-1]
            # Use unique filename with timestamp
            filename = f"{username}_{int(time.time())}.{ext}"
            filepath = os.path.join(upload_dir, filename)

            # Delete old image if it exists and has a different name
            if user.profile_image:
                old_path = os.path.join(upload_dir, user.profile_image)
                if os.path.exists(old_path) and user.profile_image != filename:
                    try:
                        os.remove(old_path)
                    except Exception as e:
                        print(f"[Warning] Gagal menghapus foto lama: {e}")

            # Save the new image
            with open(filepath, "wb") as f:
                f.write(base64.b64decode(imgstr))

            user.profile_image = filename
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Gagal mengunggah foto: {str(e)}")

    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=409, detail="Email atau Username sudah digunakan."
        ) from error

    return {"message": "User berhasil diperbarui.", "user": user}


def delete_user_action(username: str, session: Session):
    user = session.get(User, username)
    if not user:
        raise HTTPException(status_code=404, detail="User tidak ditemukan.")
    session.delete(user)
    session.commit()
    return {"message": "User berhasil dihapus permanen."}
