from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.database import get_db
from app.dependencies import (
    get_current_user, require_role, get_current_school, require_active_subscription
)
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student, Guardian
from app.models.staff import Staff, ClassAssignment
from app.models.homework import Homework
from app.schemas.homework import HomeworkCreate, HomeworkUpdate, HomeworkResponse

router = APIRouter()


def _teacher_owns_class(db, school_id, user, grade_level, section):
    if user.role == UserRole.ADMIN:
        return True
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


@router.post("/", response_model=HomeworkResponse, status_code=status.HTTP_201_CREATED)
def create_homework(
    payload: HomeworkCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    if not _teacher_owns_class(db, school.id, current_user, payload.grade_level, payload.section):
        raise HTTPException(status_code=403, detail="Not your class")
    hw = Homework(
        school_id=school.id,
        grade_level=payload.grade_level,
        section=payload.section,
        subject=payload.subject,
        description=payload.description,
        due_date=payload.due_date,
        academic_year=payload.academic_year,
        created_by=current_user.id,
    )
    db.add(hw)
    db.commit()
    db.refresh(hw)
    return hw


@router.get("/", response_model=list[HomeworkResponse])
def list_homework(
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(Homework).filter(
        Homework.school_id == school.id, Homework.is_active == True
    )
    if current_user.role == UserRole.TEACHER:
        staff = db.query(Staff).filter(Staff.user_id == current_user.id, Staff.school_id == school.id).first()
        if not staff:
            return []
        assigned = db.query(ClassAssignment).filter(
            ClassAssignment.school_id == school.id, ClassAssignment.staff_id == staff.id
        ).all()
        if not assigned:
            return []
        conds = [and_(Homework.grade_level == a.grade_level,
                      Homework.section == a.section if a.section is not None else Homework.section.is_(None))
                 for a in assigned]
        q = q.filter(or_(*conds))
    elif current_user.role == UserRole.PARENT:
        children = db.query(Student).join(Guardian).filter(
            Guardian.user_id == current_user.id, Student.school_id == school.id
        ).all()
        if not children:
            return []
        conds = [and_(Homework.grade_level == c.grade_level,
                      Homework.section == c.section if c.section is not None else Homework.section.is_(None))
                 for c in children]
        q = q.filter(or_(*conds))
    return q.order_by(Homework.created_at.desc()).all()


@router.put("/{homework_id}", response_model=HomeworkResponse)
def update_homework(
    homework_id: int,
    payload: HomeworkUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    hw = db.query(Homework).filter(
        Homework.id == homework_id, Homework.school_id == school.id
    ).first()
    if not hw:
        raise HTTPException(status_code=404, detail="Homework not found")
    if current_user.role == UserRole.TEACHER and hw.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own homework")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(hw, field, value)
    db.commit()
    db.refresh(hw)
    return hw


@router.delete("/{homework_id}")
def delete_homework(
    homework_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    hw = db.query(Homework).filter(
        Homework.id == homework_id, Homework.school_id == school.id
    ).first()
    if not hw:
        raise HTTPException(status_code=404, detail="Homework not found")
    if current_user.role == UserRole.TEACHER and hw.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own homework")
    hw.is_active = False
    db.commit()
    return {"message": "Homework deleted"}