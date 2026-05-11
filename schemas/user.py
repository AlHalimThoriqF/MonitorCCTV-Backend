from datetime import datetime
from pydantic import BaseModel, Field
from models.enums import UserRole, Gender

class UserBase(BaseModel):
    username: str
    full_name: str
    email: str | None = None
    phone: str | None = None
    role: UserRole
    is_active: bool = True
    is_face_verified: bool = False
    gender: Gender | None = None

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    gender: Gender | None = None

class UserResponse(UserBase):
    photo: str | None = None
    structural_title: str | None = None
    nidn: str | None = None
    nis: str | None = None
    study_program: str | None = None
    nim: str | None = None
    angkatan: int | None = None
    functional_title: str | None = None
    employment_status: str | None = None
    contact: dict | None = None
    today_status: str | None = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class UserListResponse(BaseModel):
    users: list[UserResponse]

class UserDetailResponse(BaseModel):
    user: UserResponse

class UserUpdateResponse(BaseModel):
    message: str
    user: UserResponse

class StudentProfileResponse(BaseModel):
    id: str
    user_id: str
    nim: str
    study_program: str
    angkatan: int
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    username: str | None = None
    is_active: bool | None = None
    role: str | None = None
    gender: Gender | None = None
    user: UserResponse | None = None

    class Config:
        from_attributes = True

class StudentProfileListResponse(BaseModel):
    student_profiles: list[StudentProfileResponse]

class StudentProfileDetailResponse(BaseModel):
    message: str | None = None
    student_profile: StudentProfileResponse

class StaffAcademicProfileResponse(BaseModel):
    id: str
    user_id: str
    nidn: str
    nis: str | None = None
    structural_title: str | None = None
    functional_title: str | None = None
    employment_status: str | None = None
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    username: str | None = None
    is_active: bool | None = None
    role: str | None = None
    gender: Gender | None = None
    user: UserResponse | None = None

    class Config:
        from_attributes = True

class StaffAcademicProfileListResponse(BaseModel):
    staff_academic_profiles: list[StaffAcademicProfileResponse]

class StaffAcademicProfileDetailResponse(BaseModel):
    message: str | None = None
    staff_academic_profile: StaffAcademicProfileResponse

