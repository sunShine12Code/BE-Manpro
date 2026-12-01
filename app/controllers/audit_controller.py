from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.audit_schema import AuditLogResponse
from app.schemas.common_schema import PaginatedData, StandardResponse
from app.services import audit_service


async def list_audit_logs(
    db: AsyncSession,
    *,
    entity_type: Optional[str],
    action: Optional[str],
    user_id: Optional[int],
    page: int,
    limit: int,
) -> StandardResponse[PaginatedData[AuditLogResponse]]:
    data = await audit_service.list_audit_logs(
        db,
        entity_type=entity_type,
        action=action,
        user_id=user_id,
        page=page,
        limit=limit,
    )
    return StandardResponse(
        success=True,
        message="Audit logs retrieved successfully",
        data=data,
    )
