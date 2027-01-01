from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.utils.security import hash_password, verify_password

router = APIRouter()


class CredentialsChange(BaseModel):
    current_password: str
    new_username: Optional[str] = None
    new_password: Optional[str] = None


@router.post("/me/credentials")
def change_credentials(
    payload: CredentialsChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Any logged-in user can change their own username and/or password."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    changed = False

    if payload.new_username and payload.new_username.strip() != current_user.username:
        new_username = payload.new_username.strip()
        taken = db.query(User).filter(
            User.username == new_username, User.id != current_user.id
        ).first()
        if taken:
            raise HTTPException(status_code=409, detail="That username is already taken")
        current_user.username = new_username
        changed = True

    if payload.new_password:
        if len(payload.new_password) < 6:
            raise HTTPException(status_code=400, detail="New password must be at least 6 characters")
        current_user.hashed_password = hash_password(payload.new_password)
        changed = True

    if not changed:
        raise HTTPException(status_code=400, detail="Type a new username or a new password")

        db.commit()
    return {"message": "Saved", "username": current_user.username}


class EmailUpdate(BaseModel):
    email: str


@router.post("/me/email")
def set_my_email(
    payload: EmailUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save the logged-in user's email (Chapa needs it for the payment receipt)."""
    email = (payload.email or "").strip().lower()
    if (not email or " " in email or "@" not in email
            or "." not in email.rsplit("@", 1)[-1]):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    other = db.query(User).filter(User.email == email, User.id != current_user.id).first()
    if other:
        raise HTTPException(status_code=409, detail="This email is already used by another account")
    current_user.email = email
    db.commit()
    return {"email": email}