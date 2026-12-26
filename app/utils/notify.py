from sqlalchemy.orm import Session

from app.models.student import Guardian
from app.models.notification import DeviceToken
from app.utils import push


def notify_users(db: Session, school_id: int, user_ids, title: str, body: str,
                 data: dict | None = None) -> int:
    if not user_ids:
        return 0
    tokens = [r[0] for r in db.query(DeviceToken.token).filter(
        DeviceToken.school_id == school_id,
        DeviceToken.user_id.in_(list(user_ids)),
        DeviceToken.is_active == True,
    ).all()]
    sent = 0
    for t in tokens:
        if push.send_push(t, title, body, data):
            sent += 1
    return sent


def notify_parents_of_school(db: Session, school_id: int, title: str, body: str,
                             data: dict | None = None) -> int:
    from app.models.student import Student
    user_ids = {r[0] for r in db.query(Guardian.user_id).join(
        Student, Student.id == Guardian.student_id
    ).filter(
        Student.school_id == school_id,
        Student.is_active == True,
        Guardian.is_active == True,
        Guardian.user_id.isnot(None),
    ).all()}
    return notify_users(db, school_id, user_ids, title, body, data)


def notify_student_parents(db: Session, school_id: int, student_id: int,
                           title: str, body: str, data: dict | None = None) -> int:
    user_ids = [r[0] for r in db.query(Guardian.user_id).filter(
        Guardian.student_id == student_id,
        Guardian.user_id.isnot(None),
        Guardian.is_active == True,
    ).all()]
    if not user_ids:
        return 0
    tokens = [r[0] for r in db.query(DeviceToken.token).filter(
        DeviceToken.school_id == school_id,
        DeviceToken.user_id.in_(user_ids),
        DeviceToken.is_active == True,
    ).all()]
    sent = 0
    for t in tokens:
        if push.send_push(t, title, body, data):
            sent += 1
    return sent