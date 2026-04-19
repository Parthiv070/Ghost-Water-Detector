from typing import Any
from sqlalchemy.orm import Session
from ..models.audit_log import AuditLog


def log_action(db: Session, user_id: int | None, action: str, details: dict[str, Any] | None = None) -> None:
    entry = AuditLog(user_id=user_id, action=action, details=details or {})
    db.add(entry)
    db.flush()
