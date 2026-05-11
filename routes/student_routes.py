from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from extensions import get_db
from models import StudentProfile, User
from models.enums import UserRole
from routes.auth_routes import require_auth
from routes.route_utils import (
    _raise_user_conflict,
    _ensure_required,
    _normalize_email,
    _raise_profile_conflict,
    _build_user_payload,
    _normalize_study_program_input,
    _get_or_404,
    _update_linked_user,
    _save,
    _clean
)
from schemas.user import StudentProfileListResponse, StudentProfileDetailResponse

router = APIRouter(prefix="/profiles/students", tags=["students"])

@router.get("", response_model=StudentProfileListResponse)
def list_students(
    _: object = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    return {"student_profiles": session.query(StudentProfile).all()}

@router.post("", response_model=StudentProfileDetailResponse)
async def create_student(
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    data = await request.json()
    

    _ensure_required(data, ["full_name", "nim", "study_program", "angkatan"])

    username = _clean(data.get("nim") or data.get("username"))
    email = _normalize_email(data.get("email"))
    _raise_user_conflict(session, username, email)
    _raise_profile_conflict(session, StudentProfile, "nim", _clean(data.get("nim")), "Student profile")

    user = _build_user_payload(data, "nim", UserRole.student)
    try:
        session.add(user)
        session.flush()

        profile_payload = {
            "nim": data.get("nim"),
            "angkatan": data.get("angkatan"),
            "study_program": _normalize_study_program_input(data),
            "user_id": user.username
        }
        item = StudentProfile(**profile_payload)
        session.add(item)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="Student profile sudah ada atau NIM sudah digunakan.") from error

    return {
        "message": "Student profile berhasil ditambahkan. Akun login dibuat otomatis dengan password default usmjaya.",
        "student_profile": item,
    }

@router.put("/{item_id}", response_model=StudentProfileDetailResponse)
async def update_student(
    item_id: str,
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, StudentProfile, item_id, "Student profile")
    data = await request.json()

    updated_username = _clean(data.get("nim")) if "nim" in data else item.user.username if item.user else None
    
    # Keep existing email if not provided in update
    updated_email = _normalize_email(data.get("email")) if "email" in data else item.user.email if item.user else None
    _raise_user_conflict(
        session,
        updated_username,
        updated_email,
        ignore_username=item.user_id,
    )
    if "nim" in data:
        _raise_profile_conflict(
            session,
            StudentProfile,
            "nim",
            _clean(data.get("nim")),
            "Student profile",
            ignore_profile_id=item.id,
        )

    if item.user:
        _update_linked_user(item.user, data, username_key="nim")
        if "nim" in data:
            new_val = _clean(data.get("nim"))
            if new_val and new_val != item.user.username:
                item.user.username = new_val
                item.user_id = new_val
    
    if "nim" in data:
        item.nim = _clean(data.get("nim"))
    if "angkatan" in data:
        item.angkatan = data.get("angkatan")
    if "study_program" in data:
        item.study_program = _normalize_study_program_input(data)
        
    _save(session, "Student profile sudah ada atau NIM sudah digunakan.")
    return {"message": "Student profile berhasil diperbarui.", "student_profile": item}

@router.delete("/{item_id}")
def delete_student(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, StudentProfile, item_id, "Student profile")
    user = item.user
    
    # Hapus profil
    session.delete(item)
    
    # Hapus user jika ada
    if user:
        session.delete(user)
        
    session.commit()
    return {"message": "Student profile dan akun terkait berhasil dihapus permanen."}
