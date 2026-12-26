from pydantic import BaseModel
from typing import Optional, List
from datetime import date
from app.models.attendance import StudentAttendanceStatus


class AttendanceEntry(BaseModel):
    student_id: int
    status: StudentAttendanceStatus = StudentAttendanceStatus.PRESENT
    notes: Optional[str] = None


class AttendanceBulkCreate(BaseModel):
    date: date
    entries: List[AttendanceEntry]


class StudentAttendanceResponse(BaseModel):
    id: int
    student_id: int
    student_name: Optional[str] = None
    date: date
    status: StudentAttendanceStatus
    notes: Optional[str]

    class Config:
        from_attributes = True


class ClassAttendanceResponse(BaseModel):
    date: date
    grade_level: str
    section: Optional[str]
    total_students: int
    marked: int
    present: int
    absent: int
    late: int
    excused: int
    entries: List[StudentAttendanceResponse]


class StudentAttendanceReportItem(BaseModel):
    student_id: int
    full_name: str
    present: int
    absent: int
    late: int
    excused: int
    total_marked: int
    attendance_rate: float  # present + late + excused over total_marked


class ClassAttendanceReport(BaseModel):
    grade_level: str
    section: Optional[str]
    year: int
    month: int
    items: List[StudentAttendanceReportItem]