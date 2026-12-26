from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.models.user import User, UserRole
from app.database import get_db
from app.models.user import User
from app.models.school import School
from app.models.token import RefreshToken
from app.schemas.user import (
    UserLogin, TokenResponse, UserResponse, RefreshRequest, LogoutRequest
)
from app.utils.security import (
    verify_password, create_access_token, create_refresh_token, decode_token
)

router = APIRouter()


def _persist_refresh_token(db: Session, user_id: int, token: str):
    expires = datetime.utcnow() + timedelta(days=7)
    db.add(RefreshToken(user_id=user_id, token=token, expires_at=expires))
    db.commit()


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    # --- super admin path: empty school_code, must be SUPER_ADMIN ---
    if not payload.school_code:
        user = db.query(User).filter(
            User.username == payload.username,
            User.role == UserRole.SUPER_ADMIN,
        ).first()
        if not user or not verify_password(payload.password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

        access = create_access_token({
            "sub": str(user.id), "role": user.role.value, "school_id": None
        })
        refresh = create_refresh_token({"sub": str(user.id)})
        _persist_refresh_token(db, user.id, refresh)

        return TokenResponse(
            access_token=access, refresh_token=refresh,
            user=UserResponse.model_validate(user),
        )

    # --- school-scoped path: school_code + username + password ---
    school = db.query(School).filter(
        School.code == payload.school_code, School.is_active == True
    ).first()
    if not school:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid school code")

    user = db.query(User).filter(
        User.username == payload.username,
        User.school_id == school.id,
    ).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    access = create_access_token({
        "sub": str(user.id), "role": user.role.value, "school_id": school.id
    })
    refresh = create_refresh_token({"sub": str(user.id)})
    _persist_refresh_token(db, user.id, refresh)

    return TokenResponse(
        access_token=access, refresh_token=refresh,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        data = decode_token(payload.refresh_token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    stored = db.query(RefreshToken).filter(
        RefreshToken.token == payload.refresh_token,
        RefreshToken.revoked == 0,
    ).first()
    if not stored:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked or unknown")

    user = db.query(User).filter(User.id == int(data["sub"])).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    stored.revoked = 1
    db.commit()

    access = create_access_token({
        "sub": str(user.id), "role": user.role.value, "school_id": user.school_id
    })
    new_refresh = create_refresh_token({"sub": str(user.id)})
    _persist_refresh_token(db, user.id, new_refresh)

    return TokenResponse(
        access_token=access,
        refresh_token=new_refresh,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout")
def logout(payload: LogoutRequest, db: Session = Depends(get_db)):
    stored = db.query(RefreshToken).filter(
        RefreshToken.token == payload.refresh_token
    ).first()
    if stored:
        stored.revoked = 1
        db.commit()
    return {"message": "Logged out"}