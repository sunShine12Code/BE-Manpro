from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_model import User
from app.schemas.auth_schema import LoginResponse, UserProfileResponse
from app.schemas.common_schema import StandardResponse
from app.services import auth_service


async def login(
    db: AsyncSession, username: str, password: str
) -> LoginResponse:
    """Authenticate credentials and return OAuth2 bearer token payload."""
    return await auth_service.authenticate_user(db=db, username=username, password=password)


async def get_me(current_user: User) -> StandardResponse[UserProfileResponse]:
    """Return the authenticated user's profile inside StandardResponse."""
    profile = UserProfileResponse.model_validate(current_user)
    return StandardResponse(
        success=True,
        message="User profile retrieved successfully",
        data=profile,
    )


async def logout(_current_user: User) -> StandardResponse[None]:
    """Confirm stateless JWT logout for client token clearance."""
    return StandardResponse(
        success=True,
        message="Logged out successfully",
        data=None,
    )
