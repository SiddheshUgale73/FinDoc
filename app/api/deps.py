from typing import AsyncGenerator
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.user import User
from app.schemas.token import TokenPayload

# OAuth2 bearer token lookup URL
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to yield database sessions per request, ensuring clean release."""
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_current_user(
    db: AsyncSession = Depends(get_db), token: str = Depends(oauth2_scheme)
) -> User:
    """Authorize a request by verifying the JWT token and returning the current user."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            raise credentials_exception
        token_payload = TokenPayload(sub=user_id_str)
    except JWTError:
        raise credentials_exception

    try:
        user_id = int(token_payload.sub)
    except ValueError:
        raise credentials_exception

    # Query the user from PostgreSQL
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()

    if user is None:
        raise credentials_exception
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Validate that the authenticated user is currently active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user"
        )
    return current_user


class RoleChecker:
    """Dependency guard that restricts routes to specific user roles."""

    def __init__(self, allowed_roles: list[str]) -> None:
        self.allowed_roles = allowed_roles

    def __call__(
        self, current_user: User = Depends(get_current_active_user)
    ) -> User:
        # Superuser/root account bypasses all role checks
        if current_user.is_superuser:
            return current_user

        user_role_names = [role.name for role in current_user.roles]

        # Admin role automatically has access to all routes
        if "Admin" in user_role_names:
            return current_user

        # Match roles
        if not any(role in self.allowed_roles for role in user_role_names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have the required role to access this resource.",
            )
        return current_user


class PermissionChecker:
    """Dependency guard that restricts routes based on discrete action permission scopes."""

    def __init__(self, required_permissions: list[str]) -> None:
        self.required_permissions = required_permissions

    def __call__(
        self, current_user: User = Depends(get_current_active_user)
    ) -> User:
        from app.core.permissions import get_permissions_for_roles

        # Superuser/root account bypasses all checks
        if current_user.is_superuser:
            return current_user

        user_role_names = [role.name for role in current_user.roles]

        # Admin automatically holds all permission scopes
        if "Admin" in user_role_names:
            return current_user

        # Resolve permissions for active roles
        user_permissions = get_permissions_for_roles(user_role_names)

        # Match permissions
        if not all(perm in user_permissions for perm in self.required_permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have the required permissions to perform this action.",
            )
        return current_user

