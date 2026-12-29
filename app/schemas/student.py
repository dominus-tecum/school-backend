from pydantic import BaseModel
from typing import Optional, List
from datetime import date
from app.models.student import GradeLevel


class GuardianCreate(BaseModel):
    full_name: str
    relationship_type: str
    phone: str
    email: Optional[str] = None
    user_id: Optional[int] = None


class GuardianResponse(BaseModel):
    id: int
    full_name: str
    relationship_type: str
    phone: str
    email: Optional[str]
    user_id: Optional[int] = None

    class Config:
        from_attributes = True


class EnrollmentCreate(BaseModel):
    grade_level: GradeLevel
    academic_year: str


class EnrollmentResponse(BaseModel):
    id: int
    grade_level: GradeLevel
    academic_year: str
    is_current: bool

    class Config:
        from_attributes = True


class StudentCreate(BaseModel):
    student_number: str
    full_name: str
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    grade_level: GradeLevel
    section: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    parent_username: Optional[str] = None
    parent_password: Optional[str] = None
    guardians: Optional[List[GuardianCreate]] = []


class StudentResponse(BaseModel):
    id: int
    school_id: int
    student_number: str
    full_name: str
    gender: Optional[str]
    birth_date: Optional[date]
    photo_url: Optional[str]
    grade_level: GradeLevel
    section: Optional[str]
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    is_active: bool
    guardians: List[GuardianResponse] = []

    class Config:
        from_attributes = True


class EnrollmentHistoryResponse(BaseModel):
    student_id: int
    enrollments: List[EnrollmentResponse]

class StudentUpdate(BaseModel):
    student_number: Optional[str] = None
    full_name: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    grade_level: Optional[GradeLevel] = None
    section: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    is_active: Optional[bool] = None


class GuardianUpdate(BaseModel):
    full_name: Optional[str] = None
    relationship_type: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    user_id: Optional[int] = None