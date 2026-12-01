from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_model import AuditLog
from app.schemas.audit_schema import AuditLogResponse
from app.schemas.common_schema import PaginatedData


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


async def list_audit_logs(
    db: AsyncSession,
    *,
    entity_type: Optional[str],
    action: Optional[str],
    user_id: Optional[int],
    page: int,
    limit: int,
) -> PaginatedData[AuditLogResponse]:
    """Query immutable audit_logs with filtering and pagination (pemilik only)."""
    filters = []
    if entity_type and entity_type.strip():
        filters.append(AuditLog.entity_type == entity_type.strip())
    if action and action.strip():
        filters.append(AuditLog.action == action.strip().upper())
    if user_id is not None:
        filters.append(AuditLog.user_id == user_id)

    total_stmt = select(func.count(AuditLog.id))
    if filters:
        total_stmt = total_stmt.where(*filters)
    total = int((await db.execute(total_stmt)).scalar_one())

    offset = (page - 1) * limit
    stmt = (
        select(AuditLog)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(offset)
        .limit(limit)
    )
    if filters:
        stmt = stmt.where(*filters)

    rows = (await db.execute(stmt)).scalars().all()
    items = [AuditLogResponse.model_validate(row) for row in rows]
    return PaginatedData(items=items, total=total, page=page, limit=limit)
