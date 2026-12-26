from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, get_current_school
from app.models.user import User
from app.models.school import School
from app.models.notification import DeviceToken

router = APIRouter()


class DeviceRegister(BaseModel):
    token: str
    platform: str = "android"


@router.post("/register")
def register_device(
    payload: DeviceRegister,
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    row = db.query(DeviceToken).filter(DeviceToken.token == payload.token).first()
    if row:
        row.user_id = current_user.id
        row.school_id = school.id
        row.platform = payload.platform
        row.is_active = True
    else:
        db.add(DeviceToken(
            school_id=school.id,
            user_id=current_user.id,
            platform=payload.platform,
            token=payload.token,
        ))
    db.commit()
    return {"message": "Registered"}


@router.post("/unregister")
def unregister_device(
    payload: DeviceRegister,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(DeviceToken).filter(
        DeviceToken.token == payload.token, DeviceToken.user_id == current_user.id
    ).first()
    if row:
        row.is_active = False
        db.commit()
    return {"message": "Unregistered"}