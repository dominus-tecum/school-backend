from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, case
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    require_role, get_current_school, require_active_subscription, get_current_user
)
from app.models.user import User, UserRole
from app.models.school import School
from app.models.staff import (
    Staff, ClassAssignment, StaffAttendance, Leave, LeaveBalance,
    AttendanceStatus, LeaveType, LeaveStatus
)
from app.schemas.staff import (
    StaffCreate,
    StaffUpdate,
    StaffResponse,
    ClassAssignmentCreate,
    ClassAssignmentUpdate,
    ClassAssignmentResponse,
    StaffAttendanceCreate,
    StaffAttendanceResponse,
    StaffAttendanceReportItem,
    LeaveBalanceSet,
    LeaveBalanceResponse,
    LeaveCreate,
    LeaveResponse,
    LeaveReview,
)
from app.utils.phone import normalize_phone
from app.utils.security import hash_password

router = APIRouter()


def _create_teacher_login(db: Session, school_id: int, staff: Staff,
                          username: str, password: str, role=UserRole.TEACHER):
    """Create the user account for this staff member and link it."""
    username = (username or "").strip()
    if not username:
        return None
    if not password or len(password) < 6:
        raise HTTPException(status_code=422, detail="Initial password must be at least 6 characters")
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=422, detail=f"Username '{username}' is already taken")
    user = User(
        school_id=school_id,
        username=username,
        full_name=staff.full_name,
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    staff.user_id = user.id
    return user


# ---------- staff CRUD ----------

@router.post("/", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    staff = Staff(
        school_id=school.id,
        employee_number=payload.employee_number,
        full_name=payload.full_name,
        position=payload.position,
        phone=normalize_phone(payload.phone) if payload.phone else None,
        email=payload.email,
        emirates_id=payload.emirates_id,
        nationality=payload.nationality,
        gender=payload.gender,
        birth_date=payload.birth_date,
        qualification=payload.qualification,
        license_number=payload.license_number,
        license_expiry=payload.license_expiry,
        joining_date=payload.joining_date,
    )
    db.add(staff)
    db.flush()
    if payload.username:
        _create_teacher_login(db, school.id, staff, payload.username, payload.password)
    db.commit()
    db.refresh(staff)
    return staff


@router.get("/", response_model=list[StaffResponse])
def list_staff(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    return db.query(Staff).filter(Staff.school_id == school.id).all()


@router.get("/me", response_model=StaffResponse)
def my_staff_record(
    current_user: User = Depends(require_role(UserRole.TEACHER, UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).filter(
        Staff.school_id == school.id, Staff.user_id == current_user.id
    ).first()
    if not staff:
        raise HTTPException(status_code=404, detail="No staff record linked to this user")
    return staff

@router.get("/assignments", response_model=list[ClassAssignmentResponse])
def list_assignments(
    staff_id: Optional[int] = Query(None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(ClassAssignment).filter(ClassAssignment.school_id == school.id)
    if staff_id is not None:
        q = q.filter(ClassAssignment.staff_id == staff_id)
    rows = q.order_by(ClassAssignment.id).all()
    staff_map = {s.id: s.full_name for s in db.query(Staff).filter(Staff.school_id == school.id).all()}
    return [
        ClassAssignmentResponse(
            id=a.id,
            staff_id=a.staff_id,
            staff_name=staff_map.get(a.staff_id, "Unknown"),
            grade_level=a.grade_level,
            section=a.section,
            subject=a.subject,
            academic_year=a.academic_year,
        )
        for a in rows
    ]



@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: ClassAssignmentCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    assignment = ClassAssignment(
        school_id=school.id,
        staff_id=payload.staff_id,
        grade_level=payload.grade_level,
        section=payload.section,
        subject=payload.subject,
        academic_year=payload.academic_year,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return {"id": assignment.id}


# ---------- staff attendance ----------

@router.post("/attendance", response_model=StaffAttendanceResponse,
             status_code=status.HTTP_201_CREATED)
def mark_staff_attendance(
    payload: StaffAttendanceCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).filter(
        Staff.id == payload.staff_id, Staff.school_id == school.id
    ).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff not found")

    existing = db.query(StaffAttendance).filter(
        StaffAttendance.staff_id == staff.id,
        StaffAttendance.date == payload.date,
    ).first()

    if existing:
        # update the existing record for that day
        existing.status = payload.status
        existing.notes = payload.notes
        existing.marked_by = current_user.id
        db.commit()
        db.refresh(existing)
        return existing

    record = StaffAttendance(
        school_id=school.id,
        staff_id=staff.id,
        date=payload.date,
        status=payload.status,
        notes=payload.notes,
        marked_by=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/attendance", response_model=list[StaffAttendanceResponse])
def list_staff_attendance(
    staff_id: Optional[int] = Query(None),
    on_date: Optional[date] = Query(None),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(StaffAttendance).filter(StaffAttendance.school_id == school.id)
    if staff_id is not None:
        q = q.filter(StaffAttendance.staff_id == staff_id)
    if on_date is not None:
        q = q.filter(StaffAttendance.date == on_date)
    return q.order_by(StaffAttendance.date.desc()).all()


@router.get("/attendance/report", response_model=list[StaffAttendanceReportItem])
def staff_attendance_report(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    """Monthly per-staff summary for the given year/month."""
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)

    rows = (
        db.query(
            Staff.id, Staff.full_name,
            func.sum(case((StaffAttendance.status == AttendanceStatus.PRESENT, 1), else_=0)).label("present"),
            func.sum(case((StaffAttendance.status == AttendanceStatus.ABSENT, 1), else_=0)).label("absent"),
            func.sum(case((StaffAttendance.status == AttendanceStatus.LATE, 1), else_=0)).label("late"),
            func.sum(case((StaffAttendance.status == AttendanceStatus.EXCUSED, 1), else_=0)).label("excused"),
            func.count(StaffAttendance.id).label("total"),
        )
        .join(StaffAttendance, StaffAttendance.staff_id == Staff.id)
        .filter(
            Staff.school_id == school.id,
            StaffAttendance.date >= start,
            StaffAttendance.date < end,
        )
        .group_by(Staff.id, Staff.full_name)
        .all()
    )

    return [
        StaffAttendanceReportItem(
            staff_id=r.id, full_name=r.full_name,
            present=int(r.present or 0), absent=int(r.absent or 0),
            late=int(r.late or 0), excused=int(r.excused or 0),
            total_marked=int(r.total or 0),
        )
        for r in rows
    ]


# ---------- leave balances ----------

@router.post("/leave-balances", response_model=LeaveBalanceResponse,
             status_code=status.HTTP_201_CREATED)
def set_leave_balance(
    payload: LeaveBalanceSet,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """Set (or update) the annual entitlement for a staff member and leave type."""
    staff = db.query(Staff).filter(
        Staff.id == payload.staff_id, Staff.school_id == school.id
    ).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff not found")

    balance = db.query(LeaveBalance).filter(
        LeaveBalance.staff_id == staff.id,
        LeaveBalance.leave_type == payload.leave_type,
        LeaveBalance.academic_year == payload.academic_year,
    ).first()

    if balance:
        balance.entitlement_days = payload.entitlement_days
    else:
        balance = LeaveBalance(
            school_id=school.id,
            staff_id=staff.id,
            leave_type=payload.leave_type,
            academic_year=payload.academic_year,
            entitlement_days=payload.entitlement_days,
            used_days=0,
        )
        db.add(balance)

    db.commit()
    db.refresh(balance)
    return LeaveBalanceResponse(
        id=balance.id, staff_id=balance.staff_id,
        leave_type=balance.leave_type, academic_year=balance.academic_year,
        entitlement_days=balance.entitlement_days,
        used_days=balance.used_days,
        remaining_days=balance.entitlement_days - balance.used_days,
    )


@router.get("/leave-balances", response_model=list[LeaveBalanceResponse])
def list_leave_balances(
    staff_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(LeaveBalance).filter(LeaveBalance.school_id == school.id)
    if staff_id is not None:
        q = q.filter(LeaveBalance.staff_id == staff_id)
    if academic_year is not None:
        q = q.filter(LeaveBalance.academic_year == academic_year)
    return [
        LeaveBalanceResponse(
            id=b.id, staff_id=b.staff_id, leave_type=b.leave_type,
            academic_year=b.academic_year, entitlement_days=b.entitlement_days,
            used_days=b.used_days, remaining_days=b.entitlement_days - b.used_days,
        )
        for b in q.all()
    ]


# ---------- leave requests ----------

@router.post("/leave", response_model=LeaveResponse, status_code=status.HTTP_201_CREATED)
def request_leave(
    payload: LeaveCreate,
    current_user: User = Depends(
        require_role(UserRole.ADMIN, UserRole.TEACHER)
    ),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).filter(
        Staff.id == payload.staff_id, Staff.school_id == school.id
    ).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff not found")

    # teachers can only request leave for themselves
    if current_user.role == UserRole.TEACHER and staff.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only request leave for yourself")

    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="end_date must be on or after start_date")

    days = (payload.end_date - payload.start_date).days + 1

    # Validate balance exists and enough remaining
    balance = db.query(LeaveBalance).filter(
        LeaveBalance.staff_id == staff.id,
        LeaveBalance.leave_type == payload.leave_type,
        LeaveBalance.academic_year == payload.academic_year,
    ).first()

    if not balance:
        raise HTTPException(
            status_code=400,
            detail="No leave balance configured for this staff/type/year"
        )

    remaining = balance.entitlement_days - balance.used_days
    if days > remaining:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient leave balance: requested {days}, remaining {remaining}"
        )

    leave = Leave(
        school_id=school.id,
        staff_id=staff.id,
        leave_type=payload.leave_type,
        academic_year=payload.academic_year,
        start_date=payload.start_date,
        end_date=payload.end_date,
        days=days,
        reason=payload.reason,
        status=LeaveStatus.PENDING,
        requested_by=current_user.id,
    )
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return leave


@router.get("/leave", response_model=list[LeaveResponse])
def list_leaves(
    staff_id: Optional[int] = Query(None),
    status_filter: Optional[LeaveStatus] = Query(None, alias="status"),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(Leave).filter(Leave.school_id == school.id)
    if staff_id is not None:
        q = q.filter(Leave.staff_id == staff_id)
    if status_filter is not None:
        q = q.filter(Leave.status == status_filter)

    # teachers see only their own leaves
    if current_user.role == UserRole.TEACHER:
        own = db.query(Staff).filter(Staff.user_id == current_user.id).first()
        if not own:
            return []
        q = q.filter(Leave.staff_id == own.id)

    return q.order_by(Leave.created_at.desc()).all()


@router.put("/leave/{leave_id}/review", response_model=LeaveResponse)
def review_leave(
    leave_id: int,
    payload: LeaveReview,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    leave = db.query(Leave).filter(
        Leave.id == leave_id, Leave.school_id == school.id
    ).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found")

    if leave.status != LeaveStatus.PENDING:
        raise HTTPException(status_code=400, detail="Leave already reviewed")

    if payload.status not in (LeaveStatus.APPROVED, LeaveStatus.REJECTED):
        raise HTTPException(status_code=400, detail="status must be approved or rejected")

    if payload.status == LeaveStatus.APPROVED:
        balance = db.query(LeaveBalance).filter(
            LeaveBalance.staff_id == leave.staff_id,
            LeaveBalance.leave_type == leave.leave_type,
            LeaveBalance.academic_year == leave.academic_year,
        ).first()

        if not balance:
            raise HTTPException(status_code=400, detail="Leave balance missing")

        remaining = balance.entitlement_days - balance.used_days
        if leave.days > remaining:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient balance on approval: need {leave.days}, remaining {remaining}"
            )

        balance.used_days += leave.days

    leave.status = payload.status
    leave.reviewed_by = current_user.id
    leave.reviewed_at = func.now()
    leave.review_notes = payload.review_notes

    db.commit()
    db.refresh(leave)
    return leave

@router.put("/{staff_id}", response_model=StaffResponse)
def update_staff(
    staff_id: int,
    payload: StaffUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).filter(
        Staff.id == staff_id, Staff.school_id == school.id
    ).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff not found")
    data = payload.model_dump(exclude_unset=True)
    new_username = data.pop("username", None)
    new_password = data.pop("password", None)
    if data.get("phone"):
        data["phone"] = normalize_phone(data["phone"])
    for field, value in data.items():
        setattr(staff, field, value)
    if new_username and not staff.user_id:
        _create_teacher_login(db, school.id, staff, new_username, new_password)
    db.commit()
    db.refresh(staff)
    return staff


@router.delete("/{staff_id}")
def deactivate_staff(
    staff_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).filter(
        Staff.id == staff_id, Staff.school_id == school.id
    ).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff not found")
    staff.is_active = False
    db.commit()
    return {"message": "Staff deactivated"}


@router.put("/assignments/{assignment_id}", response_model=ClassAssignmentResponse)
def update_assignment(
    assignment_id: int,
    payload: ClassAssignmentUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    a = db.query(ClassAssignment).filter(
        ClassAssignment.id == assignment_id, ClassAssignment.school_id == school.id
    ).first()
    if not a:
        raise HTTPException(status_code=404, detail="Assignment not found")

    data = payload.model_dump(exclude_unset=True)

    if "staff_id" in data:
        staff = db.query(Staff).filter(
            Staff.id == data["staff_id"], Staff.school_id == school.id
        ).first()
        if not staff:
            raise HTTPException(status_code=422, detail=f"Staff {data['staff_id']} not found in this school")

    if "grade_level" in data:
        from app.models.student import GradeLevel
        try:
            GradeLevel(data["grade_level"])
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid grade_level: {data['grade_level']}")

    for field, value in data.items():
        setattr(a, field, value)
    db.commit()
    db.refresh(a)

    staff = db.query(Staff).filter(Staff.id == a.staff_id).first()
    return ClassAssignmentResponse(
        id=a.id,
        staff_id=a.staff_id,
        staff_name=staff.full_name if staff else "Unknown",
        grade_level=a.grade_level,
        section=a.section,
        subject=a.subject,
        academic_year=a.academic_year,
    )


@router.delete("/assignments/{assignment_id}")
def delete_assignment(
    assignment_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    a = db.query(ClassAssignment).filter(
        ClassAssignment.id == assignment_id, ClassAssignment.school_id == school.id
    ).first()
    if not a:
        raise HTTPException(status_code=404, detail="Assignment not found")
    db.delete(a)
    db.commit()
    return {"message": "Assignment deleted"}    