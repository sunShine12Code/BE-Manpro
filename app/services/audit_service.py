from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_model import AuditLog


def record_audit_log(
    db: AsyncSession,
    *,
    user_id: Optional[int],
    username_snapshot: str,
    action: str,
    entity_type: str,
    entity_id: Optional[int],
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Stage an immutable audit_logs entry inside the active DB transaction."""
    entry = AuditLog(
        user_id=user_id,
        username_snapshot=username_snapshot,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    db.add(entry)
    return entry
