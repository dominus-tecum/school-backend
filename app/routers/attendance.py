from datetime import date as date_type
from typing import Optional
from sqlalchemy import func, case
from fastapi import APIRouter, Depends, HTTPException, Query, status

from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    require_role, get_current_school, require_active_subscription
)
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student
from app.models.staff import Staff, ClassAssignment
from app.models.attendance import StudentAttendance, StudentAttendanceStatus
from app.schemas.attendance import (
    AttendanceBulkCreate, StudentAttendanceResponse,
    ClassAttendanceResponse, StudentAttendanceReportItem,
    ClassAttendanceReport,
)

router = APIRouter()


def _teacher_can_mark_class(
    db: Session, school_id: int, user: User,
    grade_level: str, section: Optional[str]
) -> bool:
    """
    Admin can mark any class. Teacher can mark only the class(es) assigned to them.
    """
    if user.role == UserRole.ADMIN:
        return True
    if user.role != UserRole.TEACHER:
        return False

    staff = db.query(Staff).filter(
        Staff.school_id == school_id, Staff.user_id == user.id
    ).first()
    if not staff:
        return False

    q = db.query(ClassAssignment).filter(
        ClassAssignment.school_id == school_id,
        ClassAssignment.staff_id == staff.id,
        ClassAssignment.grade_level == grade_level,
    )
    if section is not None:
        q = q.filter(ClassAssignment.section == section)
    return q.first() is not None


# ---------- mark attendance (bulk for a class) ----------

@router.post("/mark", response_model=ClassAttendanceResponse,
             status_code=status.HTTP_201_CREATED)
def mark_class_attendance(
    payload: AttendanceBulkCreate,
    grade_level: str = Query(...),
    section: Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """
    Mark attendance for a class on a given date.
    Upserts: if a record already exists for (student, date), it is updated.
    """
    if not _teacher_can_mark_class(db, school.id, current_user, grade_level, section):
        raise HTTPException(status_code=403, detail="You are not assigned to this class")

    students = db.query(Student).filter(
        Student.school_id == school.id,
        Student.grade_level == grade_level,
        Student.section == section if section is not None else Student.section.is_(None),
        Student.is_active == True,
    ).all()

    student_map = {s.id: s for s in students}

    for entry in payload.entries:
        if entry.student_id not in student_map:
            raise HTTPException(
                status_code=400,
                detail=f"Student {entry.student_id} is not in this class"
            )

        existing = db.query(StudentAttendance).filter(
            StudentAttendance.student_id == entry.student_id,
            StudentAttendance.date == payload.date,
        ).first()

        if existing:
            existing.status = entry.status
            existing.notes = entry.notes
            existing.marked_by = current_user.id
        else:
            db.add(StudentAttendance(
                school_id=school.id,
                student_id=entry.student_id,
                date=payload.date,
                status=entry.status,
                notes=entry.notes,
                marked_by=current_user.id,
            ))

    db.commit()

    records = db.query(StudentAttendance).filter(
        StudentAttendance.school_id == school.id,
        StudentAttendance.date == payload.date,
        StudentAttendance.student_id.in_(student_map.keys()),
    ).all()

    counts = {"present": 0, "absent": 0, "late": 0, "excused": 0}
    for r in records:
        counts[r.status.value] += 1

    return ClassAttendanceResponse(
        date=payload.date,
        grade_level=grade_level,
        section=section,
        total_students=len(students),
        marked=len(records),
        present=counts["present"],
        absent=counts["absent"],
        late=counts["late"],
        excused=counts["excused"],
        entries=[
            StudentAttendanceResponse(
                id=r.id, student_id=r.student_id,
                student_name=student_map[r.student_id].full_name
                if r.student_id in student_map else None,
                date=r.date, status=r.status, notes=r.notes,
            )
            for r in records
        ],
    )


# ---------- view a class's attendance for a date ----------

@router.get("/class", response_model=ClassAttendanceResponse)
def get_class_attendance(
    date: date_type = Query(...),
    grade_level: str = Query(...),
    section: Optional[str] = Query(None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    if not _teacher_can_mark_class(db, school.id, current_user, grade_level, section):
        raise HTTPException(status_code=403, detail="You are not assigned to this class")

    students = db.query(Student).filter(
        Student.school_id == school.id,
        Student.grade_level == grade_level,
        Student.section == section if section is not None else Student.section.is_(None),
        Student.is_active == True,
    ).all()
    student_map = {s.id: s for s in students}

    records = db.query(StudentAttendance).filter(
        StudentAttendance.school_id == school.id,
        StudentAttendance.date == date,
        StudentAttendance.student_id.in_(student_map.keys()),
    ).all()

    counts = {"present": 0, "absent": 0, "late": 0, "excused": 0}
    for r in records:
        counts[r.status.value] += 1

    return ClassAttendanceResponse(
        date=date, grade_level=grade_level, section=section,
        total_students=len(students),
        marked=len(records),
        present=counts["present"], absent=counts["absent"],
        late=counts["late"], excused=counts["excused"],
        entries=[
            StudentAttendanceResponse(
                id=r.id, student_id=r.student_id,
                student_name=student_map[r.student_id].full_name
                if r.student_id in student_map else None,
                date=r.date, status=r.status, notes=r.notes,
            )
            for r in records
        ],
    )


# ---------- monthly class report ----------

@router.get("/report/class", response_model=ClassAttendanceReport)
def class_monthly_report(
    grade_level: str = Query(...),
    section: Optional[str] = Query(None),
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    if not _teacher_can_mark_class(db, school.id, current_user, grade_level, section):
        raise HTTPException(status_code=403, detail="You are not assigned to this class")

    start = date_type(year, month, 1)
    end = date_type(year + 1, 1, 1) if month == 12 else date_type(year, month + 1, 1)

    students = db.query(Student).filter(
        Student.school_id == school.id,
        Student.grade_level == grade_level,
        Student.section == section if section is not None else Student.section.is_(None),
        Student.is_active == True,
    ).all()

    if not students:
        return ClassAttendanceReport(
            grade_level=grade_level, section=section, year=year, month=month, items=[]
        )

    ids = [s.id for s in students]

    rows = (
        db.query(
            StudentAttendance.student_id,
            func.sum(case((StudentAttendance.status == StudentAttendanceStatus.PRESENT, 1), else_=0)).label("present"),
            func.sum(case((StudentAttendance.status == StudentAttendanceStatus.ABSENT, 1), else_=0)).label("absent"),
            func.sum(case((StudentAttendance.status == StudentAttendanceStatus.LATE, 1), else_=0)).label("late"),
            func.sum(case((StudentAttendance.status == StudentAttendanceStatus.EXCUSED, 1), else_=0)).label("excused"),
            func.count(StudentAttendance.id).label("total"),
        )
        .filter(
            StudentAttendance.student_id.in_(ids),
            StudentAttendance.date >= start,
            StudentAttendance.date < end,
        )
        .group_by(StudentAttendance.student_id)
        .all()
    )
    row_map = {r.student_id: r for r in rows}

    items = []
    for s in students:
        r = row_map.get(s.id)
        present = int(r.present or 0) if r else 0
        absent = int(r.absent or 0) if r else 0
        late = int(r.late or 0) if r else 0
        excused = int(r.excused or 0) if r else 0
        total = int(r.total or 0) if r else 0
        rate = ((present + late + excused) / total * 100.0) if total else 0.0
        items.append(StudentAttendanceReportItem(
            student_id=s.id, full_name=s.full_name,
            present=present, absent=absent, late=late, excused=excused,
            total_marked=total, attendance_rate=round(rate, 2),
        ))

    return ClassAttendanceReport(
        grade_level=grade_level, section=section, year=year, month=month, items=items
    )


# ---------- student's own attendance (for parent / admin view) ----------

@router.get("/student/{student_id}", response_model=list[StudentAttendanceResponse])
def get_student_attendance(
    student_id: int,
    start: Optional[date_type] = Query(None),
    end: Optional[date_type] = Query(None),
    current_user: User = Depends(require_role(
        UserRole.ADMIN, UserRole.TEACHER, UserRole.PARENT
    )),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # parent can only view their own child
    if current_user.role == UserRole.PARENT:
        from app.models.student import Guardian
        g = db.query(Guardian).filter(
            Guardian.student_id == student.id,
            Guardian.user_id == current_user.id,
        ).first()
        if not g:
            raise HTTPException(status_code=403, detail="Not your child")
    elif current_user.role == UserRole.TEACHER:
        if not _teacher_can_mark_class(db, school.id, current_user, student.grade_level, student.section):
            raise HTTPException(status_code=403, detail="You are not assigned to this class")

    q = db.query(StudentAttendance).filter(
        StudentAttendance.student_id == student.id
    )
    if start:
        q = q.filter(StudentAttendance.date >= start)
    if end:
        q = q.filter(StudentAttendance.date <= end)

    return [
        StudentAttendanceResponse(
            id=r.id, student_id=r.student_id, student_name=student.full_name,
            date=r.date, status=r.status, notes=r.notes,
        )
        for r in q.order_by(StudentAttendance.date.desc()).all()
    ]