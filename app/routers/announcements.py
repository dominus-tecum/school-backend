from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    get_current_user, require_role, get_current_school, require_active_subscription,
)
from app.models.user import User, UserRole
from app.models.school import School
from app.models.announcement import Announcement
from app.schemas.announcement import (
    AnnouncementCreate, AnnouncementUpdate, AnnouncementResponse,
)
from app.utils.notify import notify_parents_of_school

router = APIRouter()


@router.get("/", response_model=list[AnnouncementResponse])
def list_announcements(
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(Announcement).filter(
        Announcement.school_id == school.id,
        Announcement.is_active == True,
    )
    if current_user.role == UserRole.PARENT:
        q = q.filter(Announcement.audience.in_(["parents", "all"]))
    elif current_user.role == UserRole.TEACHER:
        q = q.filter(Announcement.audience == "all")
    elif current_user.role not in (UserRole.ADMIN, UserRole.FINANCE):
        return []
    return q.order_by(Announcement.is_urgent.desc(), Announcement.created_at.desc()).all()


@router.get("/unread-count")
def announcements_unread_count(
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(Announcement).filter(
        Announcement.school_id == school.id,
        Announcement.is_active == True,
    )
    if current_user.role == UserRole.PARENT:
        q = q.filter(Announcement.audience.in_(["parents", "all"]))
    elif current_user.role == UserRole.TEACHER:
        q = q.filter(Announcement.audience == "all")
    elif current_user.role not in (UserRole.ADMIN, UserRole.FINANCE):
        return {"count": 0}
    if current_user.announcements_read_at:
        q = q.filter(Announcement.created_at > current_user.announcements_read_at)
    return {"count": q.count()}


@router.post("/mark-read")
def mark_announcements_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.announcements_read_at = datetime.now(timezone.utc)
    db.commit()
    return {"count": 0}


@router.post("/", response_model=AnnouncementResponse, status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    a = Announcement(
        school_id=school.id,
        title=payload.title,
        body=payload.body,
        audience=payload.audience,
        is_urgent=payload.is_urgent,
        created_by=current_user.id,
    )
    db.add(a)
    db.commit()
    db.refresh(a)

    title = ("URGENT: " if payload.is_urgent else "") + payload.title
    if payload.audience in ("parents", "all"):
        notify_parents_of_school(db, school.id, title, payload.body[:120],
                                 {"announcement_id": a.id, "type": "announcement"})
    return a


@router.put("/{announcement_id}", response_model=AnnouncementResponse)
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    a = db.query(Announcement).filter(
        Announcement.id == announcement_id, Announcement.school_id == school.id
    ).first()
    if not a:
        raise HTTPException(status_code=404, detail="Announcement not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(a, field, value)
    db.commit()
    db.refresh(a)
    return a


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    a = db.query(Announcement).filter(
        Announcement.id == announcement_id, Announcement.school_id == school.id
    ).first()
    if not a:
        raise HTTPException(status_code=404, detail="Announcement not found")
    a.is_active = False
    db.commit()
    return {"message": "Announcement deleted"}