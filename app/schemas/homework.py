from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class HomeworkCreate(BaseModel):
    grade_level: str
    section: Optional[str] = None
    subject: str
    description: str
    due_date: Optional[str] = None
    academic_year: str


class HomeworkUpdate(BaseModel):
    grade_level: Optional[str] = None
    section: Optional[str] = None
    subject: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None
    academic_year: Optional[str] = None


class HomeworkResponse(BaseModel):
    id: int
    grade_level: str
    section: Optional[str]
    subject: str
    description: str
    due_date: Optional[str]
    academic_year: str
    created_by: Optional[int]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True