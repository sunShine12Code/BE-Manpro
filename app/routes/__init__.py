from fastapi import APIRouter

from app.routes.audit_route import router as audit_router
from app.routes.auth_route import router as auth_router
from app.routes.batch_route import router as batch_router
from app.routes.ingredient_route import router as ingredient_router
from app.routes.reminder_route import router as reminder_router
from app.schemas.common_schema import StandardResponse

api_router = APIRouter()


@api_router.get(
    "/health",
    tags=["Health"],
    response_model=StandardResponse[dict[str, str]],
)
async def health_check() -> StandardResponse[dict[str, str]]:
    """Public healthcheck endpoint for container and uptime probes."""
    return StandardResponse(
        success=True,
        message="Service is healthy",
        data={"status": "healthy"},
    )


api_router.include_router(auth_router)
api_router.include_router(ingredient_router)
api_router.include_router(batch_router)
api_router.include_router(reminder_router)
api_router.include_router(audit_router)
