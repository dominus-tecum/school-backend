from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role, get_current_school
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student, Guardian
from app.models.exam import Exam, Question, StudentScore
from app.utils.grades import is_kg
from app.schemas.parent import ChildResponse, ChildExamResponse

router = APIRouter()


def parent_children(db: Session, school_id: int, user: User):
    return db.query(Student).join(
        Guardian, Guardian.student_id == Student.id
    ).filter(
        Guardian.user_id == user.id,
        Guardian.is_active == True,
        Student.school_id == school_id,
        Student.is_active == True,
    ).all()


def get_own_child(db: Session, school_id: int, user: User, student_id: int) -> Student:
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school_id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    link = db.query(Guardian).filter(
        Guardian.student_id == student.id,
        Guardian.user_id == user.id,
        Guardian.is_active == True,
    ).first()
    if not link:
        raise HTTPException(status_code=403, detail="Not your child")
    return student


@router.get("/children", response_model=list[ChildResponse])
def my_children(
    current_user: User = Depends(require_role(UserRole.PARENT)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    return [
        ChildResponse(
            id=s.id,
            full_name=s.full_name,
            student_number=s.student_number,
            grade_level=s.grade_level.value if hasattr(s.grade_level, "value") else str(s.grade_level),
            section=s.section,
            photo_url=s.photo_url,
            is_kg=is_kg(s.grade_level),
        )
        for s in parent_children(db, school.id, current_user)
    ]


@router.get("/children/{student_id}/exams", response_model=list[ChildExamResponse])
def child_exams(
    student_id: int,
    current_user: User = Depends(require_role(UserRole.PARENT)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = get_own_child(db, school.id, current_user, student_id)

    q = db.query(Exam).filter(
        Exam.school_id == school.id,
        Exam.is_active == True,
        Exam.grade_level == student.grade_level,
    )
    if student.section:
        q = q.filter(or_(Exam.section == student.section, Exam.section.is_(None)))
    else:
        q = q.filter(Exam.section.is_(None))

    now = datetime.now(timezone.utc)
    out = []
    for exam in q.order_by(Exam.date.desc(), Exam.id.desc()).all():
        release = exam.diagnostic_release_date
        if release is not None and release.tzinfo is None:
            release = release.replace(tzinfo=timezone.utc)
        released = bool(release and now >= release)

        obtained = pct = None
        if released:
            rows = db.query(StudentScore).join(Question).filter(
                StudentScore.student_id == student.id,
                Question.exam_id == exam.id,
            ).with_entities(StudentScore.marks_awarded).all()
            if rows:  # only when the teacher has actually marked it
                obtained = round(sum(r[0] or 0 for r in rows), 2)
                pct = round((obtained / exam.total_marks * 100) if exam.total_marks else 0, 2)
        out.append(ChildExamResponse(
            id=exam.id, subject=exam.subject, term=exam.term,
            academic_year=exam.academic_year, date=exam.date,
            total_marks=exam.total_marks, released=released,
            obtained_marks=obtained, percentage=pct,
        ))
    return out