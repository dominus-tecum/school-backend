"""Explicit business-action logging for sensitive operations."""
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def log_action(db: Session, *, school_id, user_id, username, action: str,
               entity: str | None = None, entity_id: Any = None,
               details: dict | None = None) -> None:
    """Write one business-audit row. Never raises — logging must not break the request."""
    try:
        db.add(AuditLog(
            school_id=school_id,
            user_id=user_id,
            username=username,
            method="ACTION",
            path="",
            action=action,
            entity=entity,
            entity_id=None if entity_id is None else str(entity_id),
            details=details or None,
        ))
        db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        print("audit log_action failed:", e, flush=True)


def log_user(db: Session, user, action: str, entity=None, entity_id=None, details=None) -> None:
    """Convenience: log an action done by the currently logged-in user."""
    log_action(
        db,
        school_id=getattr(user, "school_id", None),
        user_id=getattr(user, "id", None),
        username=getattr(user, "username", None),
        action=action,
        entity=entity,
        entity_id=entity_id,
        details=details,
    )