from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ChildResponse(BaseModel):
    id: int
    full_name: str
    student_number: str
    grade_level: str
    section: Optional[str]
    photo_url: Optional[str] = None
    is_kg: bool


class ChildExamResponse(BaseModel):
    id: int
    subject: str
    term: str
    academic_year: str
    date: Optional[datetime] = None
    total_marks: float
    released: bool
    obtained_marks: Optional[float] = None
    percentage: Optional[float] = None