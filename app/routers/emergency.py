from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role, get_current_school
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student
from app.models.emergency import EmergencyAlert
from app.schemas.emergency import EmergencyAlertCreate, EmergencyAlertResponse
from app.utils.notify import notify_student_parents

router = APIRouter()


@router.post("/students/{student_id}/emergency", response_model=EmergencyAlertResponse,
             status_code=status.HTTP_201_CREATED)
def log_emergency_alert(
    student_id: int,
    payload: EmergencyAlertCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    alert = EmergencyAlert(
        school_id=school.id,
        student_id=student.id,
        channel=payload.channel,
        phone=payload.phone,
        message=payload.message,
        sent_by=current_user.id,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)

    notify_student_parents(
        db, school.id, student.id,
        f"Emergency — {student.full_name}",
        payload.message or "Please contact the school immediately.",
        {"student_id": student.id, "type": "emergency_alert"},
    )
    return alert


@router.get("/students/{student_id}/emergency", response_model=list[EmergencyAlertResponse])
def list_emergency_alerts(
    student_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return db.query(EmergencyAlert).filter(
        EmergencyAlert.student_id == student.id
    ).order_by(EmergencyAlert.created_at.desc()).all()