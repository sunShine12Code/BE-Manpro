from pydantic import BaseModel, ConfigDict


class AuthUserSummary(BaseModel):
    """Public-safe authenticated user summary (excludes hashed_password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str


class UserProfileResponse(BaseModel):
    """Current authenticated user profile response (excludes hashed_password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str
    is_active: bool


class LoginResponse(BaseModel):
    """OAuth2-compatible login response for Swagger UI Authorize modal."""

    access_token: str
    token_type: str = "bearer"
    user: AuthUserSummary
