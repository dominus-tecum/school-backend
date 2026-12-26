from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db

from app.dependencies import (
    get_current_user,
    require_role,
    get_current_school,
    require_active_subscription_if_admin,
)
from app.models.user import User, UserRole
from app.models.school import School
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.utils.security import hash_password
from app.utils.phone import normalize_phone

router = APIRouter()


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
    _sub=Depends(require_active_subscription_if_admin),
):
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")

    # determine the target school
    if current_user.role == UserRole.SUPER_ADMIN:
        if payload.school_id is None:
            raise HTTPException(status_code=400, detail="school_id is required for super_admin")
        target_school_id = payload.school_id
    else:
        # admin can only create in their own school
        if not current_user.school_id:
            raise HTTPException(status_code=400, detail="User not associated with a school")
        target_school_id = current_user.school_id

    user = User(
        school_id=target_school_id,
        username=payload.username,
        email=payload.email,
        phone=normalize_phone(payload.phone) if payload.phone else None,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        language=payload.language,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/", response_model=list[UserResponse])
def list_users(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    return db.query(User).filter(User.school_id == school.id).all()

@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role == UserRole.ADMIN and user.school_id != current_user.school_id:
        raise HTTPException(status_code=403, detail="Not your school's user")
    data = payload.model_dump(exclude_unset=True)
    if data.get("phone"):
        data["phone"] = normalize_phone(data["phone"])
    if data.get("password"):
        data["hashed_password"] = hash_password(data.pop("password"))
    for field, value in data.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}")
def deactivate_user(
    user_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role == UserRole.ADMIN and user.school_id != current_user.school_id:
        raise HTTPException(status_code=403, detail="Not your school's user")
    user.is_active = False
    db.commit()
    return {"message": "User deactivated"}

@router.get("/by-school/{school_id}", response_model=list[UserResponse])
def list_users_by_school(
    school_id: int,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    return db.query(User).filter(User.school_id == school_id).all()        