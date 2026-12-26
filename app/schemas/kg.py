from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class KgDailyReportUpsert(BaseModel):
    student_id: int
    date: date
    mood: Optional[str] = None
    meals: Optional[list[dict]] = None
    nap_minutes: Optional[int] = None
    toileting: Optional[str] = None
    notes: Optional[str] = None
    visible_to_parent: bool = True


class KgDailyReportResponse(BaseModel):
    id: int
    student_id: int
    student_name: str
    date: date
    mood: Optional[str] = None
    meals: Optional[list] = None
    nap_minutes: Optional[int] = None
    toileting: Optional[str] = None
    notes: Optional[str] = None
    visible_to_parent: bool


class KgObservationCreate(BaseModel):
    student_id: int
    domain: str
    note: str
    level: Optional[str] = None
    observed_on: date
    visible_to_parent: bool = True


class KgObservationResponse(BaseModel):
    id: int
    student_id: int
    student_name: str
    domain: str
    note: str
    level: Optional[str] = None
    observed_on: date
    visible_to_parent: bool
    created_at: datetime