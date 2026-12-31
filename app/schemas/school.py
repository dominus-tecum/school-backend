from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class SchoolCreate(BaseModel):
    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    language_default: str = "en"


class SchoolUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    logo_url: Optional[str] = None
    chapa_secret_key: Optional[str] = None
    chapa_webhook_secret: Optional[str] = None


class SchoolResponse(BaseModel):
    id: int
    name: str
    code: str
    address: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    logo_url: Optional[str]
    language_default: str
    is_active: bool

    class Config:
        from_attributes = True


class SchoolPublicResponse(BaseModel):
    name: str
    logo_url: Optional[str]
    language_default: str

    class Config:
        from_attributes = True


class SchoolMeResponse(BaseModel):
    id: int
    name: str
    code: str
    address: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    logo_url: Optional[str]
    language_default: str
    chapa_configured: bool = False

    class Config:
        from_attributes = True


class ValidateSchoolResponse(BaseModel):
    valid: bool
    name: Optional[str] = None
    logo_url: Optional[str] = None
    language_default: Optional[str] = None


class SubscriptionInfo(BaseModel):
    status: str
    plan: str
    expires_at: datetime
    is_active: bool