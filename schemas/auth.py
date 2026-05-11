from pydantic import BaseModel
from schemas.user import UserResponse

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    message: str
    token: str
    user: UserResponse
    require_face_verification: bool | None = None

class MeResponse(BaseModel):
    user: UserResponse
