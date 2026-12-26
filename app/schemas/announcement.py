from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel


class AnnouncementCreate(BaseModel):
    title: str
    body: str
    audience: Literal["parents", "all"] = "parents"
    is_urgent: bool = False


class AnnouncementUpdate(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    audience: Optional[Literal["parents", "all"]] = None
    is_urgent: Optional[bool] = None
    is_active: Optional[bool] = None


class AnnouncementResponse(BaseModel):
    id: int
    school_id: int
    title: str
    body: str
    audience: str
    is_urgent: bool
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True