from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role, get_current_school
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student
from app.models.staff import Staff, ClassAssignment

router = APIRouter()


@router.get("/my-classes")
def my_classes(
    staff_id: int | None = None,
    current_user: User = Depends(require_role(UserRole.TEACHER, UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    if current_user.role == UserRole.TEACHER:
        staff = db.query(Staff).filter(
            Staff.school_id == school.id, Staff.user_id == current_user.id
        ).first()
        if not staff:
            raise HTTPException(status_code=404, detail="No staff record linked to this teacher")
    else:
        if staff_id is None:
            raise HTTPException(status_code=400, detail="staff_id is required for admin")
        staff = db.query(Staff).filter(
            Staff.id == staff_id, Staff.school_id == school.id
        ).first()
        if not staff:
            raise HTTPException(status_code=404, detail="Staff not found")

    assignments = db.query(ClassAssignment).filter(
        ClassAssignment.school_id == school.id,
        ClassAssignment.staff_id == staff.id,
    ).all()

    classes = []
    for a in assignments:
        students = db.query(Student).filter(
            Student.school_id == school.id,
            Student.grade_level == a.grade_level,
            Student.section == a.section if a.section is not None else Student.section.is_(None),
            Student.is_active == True,
        ).all()
        classes.append({
            "assignment_id": a.id,
            "grade_level": a.grade_level,
            "section": a.section,
            "subject": a.subject,
            "academic_year": a.academic_year,
            "students": [
                {"id": s.id, "student_number": s.student_number, "full_name": s.full_name}
                for s in students
            ],
        })
    return {"classes": classes}