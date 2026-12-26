from pydantic import BaseModel, EmailStr
from typing import Optional
from app.models.user import UserRole


class UserCreate(BaseModel):
    username: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    full_name: str
    password: str
    role: UserRole = UserRole.ADMIN
    language: str = "en"
    school_id: Optional[int] = None


class UserLogin(BaseModel):
    username: str
    password: str
    school_code: str


class UserResponse(BaseModel):
    id: int
    school_id: Optional[int]
    username: str
    email: Optional[str]
    phone: Optional[str]
    full_name: str
    role: UserRole
    language: str
    is_active: bool

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    language: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None    