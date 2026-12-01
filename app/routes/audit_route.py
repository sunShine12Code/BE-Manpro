from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers import audit_controller
from app.core.database import get_db
from app.core.security import get_current_pemilik
from app.models.user_model import User
from app.schemas.audit_schema import AuditLogResponse
from app.schemas.common_schema import PaginatedData, StandardResponse

router = APIRouter(prefix="/audit-logs", tags=["Security Audit Logs"])


@router.get("", response_model=StandardResponse[PaginatedData[AuditLogResponse]])
async def list_audit_logs(
    entity_type: Optional[str] = Query(default=None, max_length=50),
    action: Optional[str] = Query(default=None, max_length=30),
    user_id: Optional[int] = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_pemilik),
) -> StandardResponse[PaginatedData[AuditLogResponse]]:
    """List immutable security audit logs (owner/pemilik only)."""
    return await audit_controller.list_audit_logs(
        db,
        entity_type=entity_type,
        action=action,
        user_id=user_id,
        page=page,
        limit=limit,
    )
