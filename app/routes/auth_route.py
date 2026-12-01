from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers import auth_controller
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user_model import User
from app.schemas.auth_schema import LoginResponse, UserProfileResponse
from app.schemas.common_schema import StandardResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    """Authenticate with username & password form fields (Swagger OAuth2 compatible)."""
    return await auth_controller.login(
        db=db,
        username=form_data.username,
        password=form_data.password,
    )


@router.get("/me", response_model=StandardResponse[UserProfileResponse])
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
) -> StandardResponse[UserProfileResponse]:
    """Retrieve the currently authenticated user's profile."""
    return await auth_controller.get_me(current_user=current_user)


@router.post("/logout", response_model=StandardResponse[None])
async def logout(
    current_user: User = Depends(get_current_user),
) -> StandardResponse[None]:
    """Stateless session termination notice for authenticated users."""
    return await auth_controller.logout(current_user)
