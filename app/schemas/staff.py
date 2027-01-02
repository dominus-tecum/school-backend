from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime
from app.models.staff import AttendanceStatus, LeaveType, LeaveStatus


class StaffCreate(BaseModel):
    employee_number: str
    full_name: str
    position: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    emirates_id: Optional[str] = None
    nationality: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    qualification: Optional[str] = None
    license_number: Optional[str] = None
    license_expiry: Optional[date] = None
    joining_date: Optional[date] = None


class StaffResponse(BaseModel):
    id: int
    school_id: int
    employee_number: str
    full_name: str
    position: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    user_id: Optional[int] = None
    emirates_id: Optional[str] = None
    nationality: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    qualification: Optional[str] = None
    license_number: Optional[str] = None
    license_expiry: Optional[date] = None
    joining_date: Optional[date] = None
    is_active: bool

    class Config:
        from_attributes = True


class ClassAssignmentCreate(BaseModel):
    staff_id: int
    grade_level: str
    section: Optional[str] = None
    subject: Optional[str] = None
    academic_year: str

class ClassAssignmentUpdate(BaseModel):
    staff_id: Optional[int] = None
    grade_level: Optional[str] = None
    section: Optional[str] = None
    subject: Optional[str] = None
    academic_year: Optional[str] = None


class ClassAssignmentResponse(BaseModel):
    id: int
    staff_id: int
    staff_name: str
    grade_level: str
    section: Optional[str]
    subject: Optional[str]
    academic_year: str

    class Config:
        from_attributes = True    


class StaffAttendanceCreate(BaseModel):
    staff_id: int
    date: date
    status: AttendanceStatus = AttendanceStatus.PRESENT
    notes: Optional[str] = None


class StaffAttendanceResponse(BaseModel):
    id: int
    staff_id: int
    date: date
    status: AttendanceStatus
    notes: Optional[str]

    class Config:
        from_attributes = True


class StaffAttendanceReportItem(BaseModel):
    staff_id: int
    full_name: str
    present: int
    absent: int
    late: int
    excused: int
    total_marked: int


class LeaveBalanceSet(BaseModel):
    staff_id: int
    leave_type: LeaveType
    academic_year: str
    entitlement_days: int


class LeaveBalanceResponse(BaseModel):
    id: int
    staff_id: int
    leave_type: LeaveType
    academic_year: str
    entitlement_days: int
    used_days: int
    remaining_days: int

    class Config:
        from_attributes = True


class LeaveCreate(BaseModel):
    staff_id: int
    leave_type: LeaveType
    academic_year: str
    start_date: date
    end_date: date
    reason: Optional[str] = None


class LeaveResponse(BaseModel):
    id: int
    staff_id: int
    leave_type: LeaveType
    academic_year: str
    start_date: date
    end_date: date
    days: int
    reason: Optional[str]
    status: LeaveStatus
    reviewed_by: Optional[int]
    reviewed_at: Optional[datetime]
    review_notes: Optional[str]

    class Config:
        from_attributes = True


class LeaveReview(BaseModel):
    status: LeaveStatus  # approved | rejected
    review_notes: Optional[str] = None

class StaffUpdate(BaseModel):
    full_name: Optional[str] = None
    position: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    employee_number: Optional[str] = None
    user_id: Optional[int] = None
    is_active: Optional[bool] = None
    username: Optional[str] = None
    password: Optional[str] = None
    emirates_id: Optional[str] = None
    nationality: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    qualification: Optional[str] = None
    license_number: Optional[str] = None
    license_expiry: Optional[date] = None
    joining_date: Optional[date] = None 