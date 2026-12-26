from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel


class EmergencyAlertCreate(BaseModel):
    channel: Literal["call", "whatsapp", "sms"]
    phone: str
    message: Optional[str] = None


class EmergencyAlertResponse(BaseModel):
    id: int
    student_id: int
    channel: str
    phone: str
    message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True