from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from controllers.user_controller import (
    delete_user_action,
    get_user_action,
    list_users_action,
    update_user_action,
)
from extensions import get_db
from models.enums import UserRole
from models.user import User
from routes.auth_routes import require_auth
from schemas.user import UserListResponse, UserDetailResponse, UserUpdateResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=UserListResponse)
def get_users(
    include_inactive: bool = True,
    search: str = None,
    _: User = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    return list_users_action(session, include_inactive, search)


@router.get("/{username}", response_model=UserDetailResponse)
def get_user(
    username: str,
    current_user: User = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    if (
        current_user.role != UserRole.admin
        and current_user.username != username
    ):
        raise HTTPException(status_code=403, detail="Akses ditolak.")
    return get_user_action(username, session)


@router.post("")
async def create_user(
    request: Request,
    _: User = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    raise HTTPException(
        status_code=405,
        detail="Penambahan user langsung dinonaktifkan. Tambahkan akun melalui data student atau staff-academic.",
    )


@router.put("/{username}", response_model=UserUpdateResponse)
async def update_user(
    username: str,
    request: Request,
    current_user: User = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    is_admin = current_user.role == UserRole.admin
    is_self = current_user.username == username

    if not is_admin and not is_self:
        raise HTTPException(status_code=403, detail="Akses ditolak.")

    data = await request.json()

    # Proteksi: non-admin tidak boleh ubah role, status aktif, atau username
    if not is_admin:
        restricted_fields = ["role", "is_active", "username"]
        for field in restricted_fields:
            if field in data:
                data.pop(field)

    return update_user_action(username, data, session)


@router.delete("/{username}")
def delete_user(
    username: str,
    _: User = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    return delete_user_action(username, session)
