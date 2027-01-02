from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role, get_current_school
from app.models.user import User, UserRole
from app.models.school import School
from app.models.audit import AuditLog

router = APIRouter()


@router.get("/")
def list_audit_logs(
    limit: int = Query(200, ge=1, le=500),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    rows = (db.query(AuditLog)
            .filter(AuditLog.school_id == school.id)
            .order_by(AuditLog.id.desc())
            .limit(limit)
            .all())
    return [
        {
            "id": r.id,
            "username": r.username or "—",
            "method": r.method,
            "path": r.path,
            "status_code": r.status_code,
            "action": r.action,
            "entity": r.entity,
            "entity_id": r.entity_id,
            "details": r.details,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]