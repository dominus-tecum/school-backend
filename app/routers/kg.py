import json
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role, get_current_school, require_active_subscription
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student, Guardian
from app.models.staff import Staff, ClassAssignment
from app.models.kg import KgDailyReport, KgObservation
from app.schemas.kg import (
    KgDailyReportUpsert, KgDailyReportResponse,
    KgObservationCreate, KgObservationResponse,
)
from app.utils.grades import is_kg
from app.utils.notify import notify_student_parents

router = APIRouter()


def _teacher_of(db: Session, school_id: int, user: User, student: Student) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    staff = db.query(Staff).filter(
        Staff.school_id == school_id, Staff.user_id == user.id, Staff.is_active == True
    ).first()
    if not staff:
        return False
    q = db.query(ClassAssignment).filter(
        ClassAssignment.school_id == school_id,
        ClassAssignment.staff_id == staff.id,
        ClassAssignment.grade_level == student.grade_level,
    )
    if student.section is None:
        q = q.filter(ClassAssignment.section.is_(None))
    else:
        q = q.filter(ClassAssignment.section == student.section)
    return q.first() is not None


def _report_out(db: Session, r: KgDailyReport) -> KgDailyReportResponse:
    student = db.query(Student).filter(Student.id == r.student_id).first()
    meals = []
    if r.meals:
        try:
            meals = json.loads(r.meals)
        except Exception:
            meals = []
    return KgDailyReportResponse(
        id=r.id, student_id=r.student_id,
        student_name=student.full_name if student else "",
        date=r.date, mood=r.mood, meals=meals,
        nap_minutes=r.nap_minutes, toileting=r.toileting,
        notes=r.notes, visible_to_parent=bool(r.visible_to_parent),
    )


def _obs_out(db: Session, o: KgObservation) -> KgObservationResponse:
    student = db.query(Student).filter(Student.id == o.student_id).first()
    return KgObservationResponse(
        id=o.id, student_id=o.student_id,
        student_name=student.full_name if student else "",
        domain=o.domain, note=o.note, level=o.level,
        observed_on=o.observed_on,
        visible_to_parent=bool(o.visible_to_parent),
        created_at=o.created_at,
    )


@router.get("/students")
def kg_students(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    rows = db.query(Student).filter(
        Student.school_id == school.id, Student.is_active == True
    ).all()
    rows = [s for s in rows if is_kg(s.grade_level) and _teacher_of(db, school.id, current_user, s)]
    return [
        {"id": s.id, "full_name": s.full_name, "student_number": s.student_number,
         "grade_level": s.grade_level.value, "section": s.section}
        for s in rows
    ]


@router.get("/reports", response_model=list[KgDailyReportResponse])
def list_reports(
    on_date: date = Query(..., alias="date"),
    student_id: Optional[int] = Query(None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(KgDailyReport).filter(
        KgDailyReport.school_id == school.id,
        KgDailyReport.date == on_date,
    )
    if student_id is not None:
        q = q.filter(KgDailyReport.student_id == student_id)
    rows = q.all()
    if current_user.role == UserRole.TEACHER:
        filtered = []
        for r in rows:
            st = db.query(Student).filter(Student.id == r.student_id).first()
            if st and _teacher_of(db, school.id, current_user, st):
                filtered.append(r)
        rows = filtered
    return [_report_out(db, r) for r in rows]


@router.post("/reports", response_model=KgDailyReportResponse)
def upsert_report(
    payload: KgDailyReportUpsert,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == payload.student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if not is_kg(student.grade_level):
        raise HTTPException(status_code=422, detail="Daily reports are only for kindergarten grades")
    if not _teacher_of(db, school.id, current_user, student):
        raise HTTPException(status_code=403, detail="Not your student")

    meals_json = json.dumps(payload.meals) if payload.meals is not None else None
    report = db.query(KgDailyReport).filter(
        KgDailyReport.student_id == student.id,
        KgDailyReport.date == payload.date,
    ).first()
    if report:
        report.mood = payload.mood
        report.meals = meals_json
        report.nap_minutes = payload.nap_minutes
        report.toileting = payload.toileting
        report.notes = payload.notes
        report.visible_to_parent = payload.visible_to_parent
        report.created_by = current_user.id
    else:
        report = KgDailyReport(
            school_id=school.id, student_id=student.id, date=payload.date,
            mood=payload.mood, meals=meals_json, nap_minutes=payload.nap_minutes,
            toileting=payload.toileting, notes=payload.notes,
            visible_to_parent=payload.visible_to_parent, created_by=current_user.id,
        )
        db.add(report)
    db.commit()
    db.refresh(report)

    if payload.visible_to_parent:
        notify_student_parents(
            db, school.id, student.id,
            "Daily update",
            f"{student.full_name} — today's update is ready",
            {"student_id": student.id, "type": "kg_daily_report"},
        )
    return _report_out(db, report)


@router.post("/observations", response_model=KgObservationResponse)
def create_observation(
    payload: KgObservationCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == payload.student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if not is_kg(student.grade_level):
        raise HTTPException(status_code=422, detail="Observations are only for kindergarten grades")
    if not _teacher_of(db, school.id, current_user, student):
        raise HTTPException(status_code=403, detail="Not your student")

    obs = KgObservation(
        school_id=school.id, student_id=student.id,
        domain=payload.domain, note=payload.note, level=payload.level,
        observed_on=payload.observed_on,
        visible_to_parent=payload.visible_to_parent,
        created_by=current_user.id,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)

    if payload.visible_to_parent:
        notify_student_parents(
            db, school.id, student.id,
            "New observation",
            f"A new observation was added for {student.full_name}",
            {"student_id": student.id, "type": "kg_observation"},
        )
    return _obs_out(db, obs)


@router.get("/observations", response_model=list[KgObservationResponse])
def list_observations(
    student_id: int = Query(...),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if not _teacher_of(db, school.id, current_user, student):
        raise HTTPException(status_code=403, detail="Not your student")
    rows = db.query(KgObservation).filter(
        KgObservation.student_id == student.id
    ).order_by(KgObservation.observed_on.desc()).all()
    return [_obs_out(db, o) for o in rows]


@router.get("/my/{student_id}")
def my_child_kg(
    student_id: int,
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    current_user: User = Depends(require_role(UserRole.PARENT)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    link = db.query(Guardian).filter(
        Guardian.student_id == student.id,
        Guardian.user_id == current_user.id,
        Guardian.is_active == True,
    ).first()
    if not link:
        raise HTTPException(status_code=403, detail="Not your child")

    rq = db.query(KgDailyReport).filter(
        KgDailyReport.student_id == student.id,
        KgDailyReport.visible_to_parent == True,
    )
    if start:
        rq = rq.filter(KgDailyReport.date >= start)
    if end:
        rq = rq.filter(KgDailyReport.date <= end)

    oq = db.query(KgObservation).filter(
        KgObservation.student_id == student.id,
        KgObservation.visible_to_parent == True,
    )
    if start:
        oq = oq.filter(KgObservation.observed_on >= start)
    if end:
        oq = oq.filter(KgObservation.observed_on <= end)

    return {
        "student": {"id": student.id, "full_name": student.full_name},
        "reports": [_report_out(db, r) for r in rq.order_by(KgDailyReport.date.desc()).all()],
        "observations": [_obs_out(db, o) for o in oq.order_by(KgObservation.observed_on.desc()).all()],
    }