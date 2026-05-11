from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from extensions import get_db
from models import StaffAcademicProfile, User
from models.enums import UserRole
from routes.auth_routes import require_auth
from routes.route_utils import (
    _ensure_required,
    _normalize_email,
    _raise_user_conflict,
    _raise_profile_conflict,
    _build_user_payload,
    _get_or_404,
    _update_linked_user,
    _save,
    _clean
)
from schemas.user import StaffAcademicProfileListResponse, StaffAcademicProfileDetailResponse

router = APIRouter(prefix="/profiles/staff-academic", tags=["staff-academic"])

@router.get("", response_model=StaffAcademicProfileListResponse)
def list_staff_academic(
    _: object = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    return {"staff_academic_profiles": session.query(StaffAcademicProfile).all()}

@router.post("", response_model=StaffAcademicProfileDetailResponse)
async def create_staff_academic(
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    data = await request.json()
    _ensure_required(data, ["full_name", "nidn"])

    username = _clean(data.get("username") or data.get("nidn"))
    email = _normalize_email(data.get("email"))
    _raise_user_conflict(session, username, email)
    _raise_profile_conflict(session, StaffAcademicProfile, "nidn", _clean(data.get("nidn")), "Staff Academic profile")
    if data.get("nis"):
        _raise_profile_conflict(session, StaffAcademicProfile, "nis", _clean(data.get("nis")), "Staff Academic profile")

    user = _build_user_payload(data, "username", UserRole.academic_staff)
    # Ensure username is set from our resolved value if _build_user_payload didn't pick it up
    user.username = username
    
    try:
        session.add(user)
        session.flush()

        profile_payload = {
            "nidn": _clean(data.get("nidn")),
            "nis": _clean(data.get("nis")),
            "structural_title": _clean(data.get("structural_title")),
            "functional_title": _clean(data.get("functional_title")),
            "employment_status": _clean(data.get("employment_status")),
            "user_id": user.username
        }
        item = StaffAcademicProfile(**profile_payload)
        session.add(item)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="Staff Academic profile sudah ada atau NIDN sudah digunakan.") from error

    return {
        "message": "Staff Academic profile berhasil ditambahkan. Akun login dibuat otomatis dengan password default usmjaya.",
        "staff_academic_profile": item,
    }

@router.put("/{item_id}", response_model=StaffAcademicProfileDetailResponse)
async def update_staff_academic(
    item_id: str,
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, StaffAcademicProfile, item_id, "Staff Academic profile")
    data = await request.json()

    updated_username = _clean(data.get("username")) if "username" in data else item.user.username if item.user else None
    updated_email = _normalize_email(data.get("email")) if "email" in data else item.user.email if item.user else None
    _raise_user_conflict(
        session,
        updated_username,
        updated_email,
        ignore_username=item.user_id,
    )
    if "nidn" in data:
        _raise_profile_conflict(
            session,
            StaffAcademicProfile,
            "nidn",
            _clean(data.get("nidn")),
            "Staff Academic profile",
            ignore_profile_id=item.id,
        )
    if "nis" in data and data.get("nis"):
        _raise_profile_conflict(
            session,
            StaffAcademicProfile,
            "nis",
            _clean(data.get("nis")),
            "Staff Academic profile",
            ignore_profile_id=item.id,
        )

    if item.user:
        _update_linked_user(item.user, data, username_key="username")
    
    if "nidn" in data:
        item.nidn = _clean(data.get("nidn"))
    if "nis" in data:
        item.nis = _clean(data.get("nis"))
    if "structural_title" in data:
        item.structural_title = _clean(data.get("structural_title"))
    if "functional_title" in data:
        item.functional_title = _clean(data.get("functional_title"))
    if "employment_status" in data:
        item.employment_status = _clean(data.get("employment_status"))
        
    _save(session, "Staff Academic profile sudah ada atau NIDN sudah digunakan.")
    return {"message": "Staff Academic profile berhasil diperbarui.", "staff_academic_profile": item}

@router.delete("/{item_id}")
def delete_staff_academic(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, StaffAcademicProfile, item_id, "Staff Academic profile")
    user = item.user
    
    # Hapus profil
    session.delete(item)
    
    # Hapus user jika ada
    if user:
        session.delete(user)
        
    session.commit()
    return {"message": "Staff Academic profile dan akun terkait berhasil dihapus permanen."}
