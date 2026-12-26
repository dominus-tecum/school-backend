from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    get_current_user, require_role, get_current_school, require_active_subscription
)
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student, Guardian
from app.models.staff import Staff, ClassAssignment
from app.models.comment import StudentComment, CommentVisibility
from app.schemas.comment import CommentCreate, CommentUpdate, CommentResponse

router = APIRouter()


def _teacher_teaches_student(db: Session, school_id: int, user: User, student: Student) -> bool:
    staff = db.query(Staff).filter(
        Staff.school_id == school_id, Staff.user_id == user.id
    ).first()
    if not staff:
        return False
    return db.query(ClassAssignment).filter(
        ClassAssignment.school_id == school_id,
        ClassAssignment.staff_id == staff.id,
        ClassAssignment.grade_level == student.grade_level,
        ClassAssignment.section == student.section,
    ).first() is not None


@router.post("/students/{student_id}/comments", response_model=CommentResponse,
             status_code=status.HTTP_201_CREATED)
def create_comment(
    student_id: int,
    payload: CommentCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if current_user.role == UserRole.TEACHER and not _teacher_teaches_student(db, school.id, current_user, student):
        raise HTTPException(status_code=403, detail="You do not teach this student")
    c = StudentComment(
        school_id=school.id,
        student_id=student.id,
        author_user_id=current_user.id,
        author_name=current_user.full_name,
        body=payload.body,
        visibility=payload.visibility,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.get("/students/{student_id}/comments", response_model=list[CommentResponse])
def list_comments(
    student_id: int,
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    q = db.query(StudentComment).filter(
        StudentComment.student_id == student.id,
        StudentComment.deleted == 0,
    )
    if current_user.role == UserRole.PARENT:
        g = db.query(Guardian).filter(
            Guardian.student_id == student.id,
            Guardian.user_id == current_user.id,
        ).first()
        if not g:
            raise HTTPException(status_code=403, detail="Not your child")
        q = q.filter(StudentComment.visibility.in_(
            [CommentVisibility.PARENTS, CommentVisibility.BOTH]
        ))
    elif current_user.role == UserRole.TEACHER:
        if not _teacher_teaches_student(db, school.id, current_user, student):
            raise HTTPException(status_code=403, detail="You do not teach this student")
    elif current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        raise HTTPException(status_code=403, detail="Not allowed")
    return q.order_by(StudentComment.created_at.desc()).all()


@router.put("/comments/{comment_id}", response_model=CommentResponse)
def update_comment(
    comment_id: int,
    payload: CommentUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    c = db.query(StudentComment).filter(
        StudentComment.id == comment_id,
        StudentComment.school_id == school.id,
        StudentComment.deleted == 0,
    ).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comment not found")
    if current_user.role == UserRole.TEACHER and c.author_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own comment")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(c, field, value)
    db.commit()
    db.refresh(c)
    return c


@router.delete("/comments/{comment_id}")
def delete_comment(
    comment_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    c = db.query(StudentComment).filter(
        StudentComment.id == comment_id,
        StudentComment.school_id == school.id,
    ).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comment not found")
    if current_user.role == UserRole.TEACHER and c.author_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own comment")
    c.deleted = 1
    db.commit()
    return {"message": "Comment deleted"}