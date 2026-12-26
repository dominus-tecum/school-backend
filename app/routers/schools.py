from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.database import get_db
from app.dependencies import (
    require_role, get_current_user, get_current_school
)
from app.models.user import User, UserRole
from app.models.school import School, Subscription
from app.schemas.school import (
    SchoolCreate, SchoolResponse, SchoolPublicResponse,
    SchoolMeResponse, ValidateSchoolResponse, SubscriptionInfo,
    SchoolUpdate,
)
from app.utils.security import generate_access_code
from app.utils.storage import upload_file, delete_file

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


# ---------- PUBLIC ----------

@router.get("/public/school/{code}", response_model=SchoolPublicResponse)
@limiter.limit("30/minute")
def get_school_public(request: Request, code: str, db: Session = Depends(get_db)):
    school = db.query(School).filter(
        School.code == code, School.is_active == True
    ).first()
    if not school:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found")
    return school


@router.post("/public/validate-school", response_model=ValidateSchoolResponse)
def validate_school(payload: dict, db: Session = Depends(get_db)):
    code = (payload or {}).get("school_code", "").strip()
    school = db.query(School).filter(
        School.code == code, School.is_active == True
    ).first()
    if not school:
        return ValidateSchoolResponse(valid=False)
    return ValidateSchoolResponse(
        valid=True,
        name=school.name,
        logo_url=school.logo_url,
        language_default=school.language_default,
    )


# ---------- SUPER ADMIN ----------

@router.post("/", response_model=SchoolResponse, status_code=status.HTTP_201_CREATED)
def create_school(
    payload: SchoolCreate,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    code = generate_access_code()
    school = School(
        name=payload.name,
        code=code,
        address=payload.address,
        phone=payload.phone,
        email=payload.email,
        language_default=payload.language_default,
    )
    db.add(school)
    db.flush()

    db.add(Subscription(
        school_id=school.id,
        status="active",
        plan="standard",
        expires_at=datetime.utcnow() + timedelta(days=365),
    ))
    db.commit()
    db.refresh(school)
    return school


# ---------- AUTHENTICATED ----------

@router.get("/me", response_model=SchoolMeResponse)
def get_my_school(
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
):
    return school


@router.get("/me/subscription", response_model=SubscriptionInfo)
def get_my_subscription(
    current_user: User = Depends(require_role(
        UserRole.ADMIN, UserRole.TEACHER, UserRole.FINANCE,
        UserRole.PARENT, UserRole.STUDENT
    )),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(
        Subscription.school_id == current_user.school_id
    ).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No subscription")
    is_active = sub.status == "active" and sub.expires_at and sub.expires_at > datetime.utcnow()
    return SubscriptionInfo(
        status=sub.status, plan=sub.plan,
        expires_at=sub.expires_at, is_active=is_active,
    )
@router.get("/", response_model=list[SchoolResponse])
def list_schools(
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    return db.query(School).order_by(School.id).all()


@router.put("/{school_id}", response_model=SchoolMeResponse)
def update_school(
    school_id: int,
    payload: SchoolUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    if current_user.role != UserRole.SUPER_ADMIN and current_user.school_id != school_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your school")

    school = db.query(School).filter(School.id == school_id).first()
    if not school:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found")

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and not (data["name"] or "").strip():
        raise HTTPException(status_code=422, detail="School name cannot be empty")

    for field, value in data.items():
        setattr(school, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(school)
    return school


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/jpg"}
MAX_LOGO_BYTES = 5 * 1024 * 1024


@router.post("/{school_id}/logo", response_model=SchoolMeResponse)
async def upload_school_logo(
    school_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    if current_user.role != UserRole.SUPER_ADMIN and current_user.school_id != school_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your school")

    school = db.query(School).filter(School.id == school_id).first()
    if not school:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found")

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only JPG/PNG images are allowed")

    content = await file.read()
    if len(content) > MAX_LOGO_BYTES:
        raise HTTPException(status_code=400, detail="Image must be ≤ 5 MB")

    old_url = school.logo_url
    try:
        school.logo_url = upload_file(
            school_id=school.id,
            category="school-logos",
            filename=file.filename,
            content=content,
            content_type=file.content_type,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Upload failed: {e}")

    db.commit()
    db.refresh(school)

    if old_url:
        delete_file(old_url)
    return school