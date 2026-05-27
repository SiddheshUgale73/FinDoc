from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api import deps
from app.core.permissions import get_permissions_for_roles
from app.models.user import User as UserModel
from app.schemas.role import Role as RoleSchema

router = APIRouter()


@router.get("/{id}/roles", response_model=List[RoleSchema])
async def read_user_roles(
    id: int,
    db: AsyncSession = Depends(deps.get_db),
    current_user: UserModel = Depends(deps.get_current_active_user),
) -> Any:
    """Retrieve roles assigned to a user.

    A user can read their own roles, but only Admins can query other users.
    """
    user_role_names = [role.name for role in current_user.roles]
    is_admin = "Admin" in user_role_names or current_user.is_superuser

    if current_user.id != id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not authorized to view this user's roles.",
        )

    # Fetch user
    result = await db.execute(
        select(UserModel).where(UserModel.id == id)
    )
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {id} not found.",
        )

    return user.roles


@router.get("/{id}/permissions", response_model=Dict[str, Any])
async def read_user_permissions(
    id: int,
    db: AsyncSession = Depends(deps.get_db),
    current_user: UserModel = Depends(deps.get_current_active_user),
) -> Any:
    """Retrieve aggregated permissions assigned to a user.

    A user can read their own permissions, but only Admins can query other users.
    """
    user_role_names = [role.name for role in current_user.roles]
    is_admin = "Admin" in user_role_names or current_user.is_superuser

    if current_user.id != id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not authorized to view this user's permissions.",
        )

    # Fetch user
    result = await db.execute(
        select(UserModel).where(UserModel.id == id)
    )
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {id} not found.",
        )

    assigned_roles = [role.name for role in user.roles]
    
    # If the user is superuser or has 'Admin' role, they possess absolute permission rights
    if user.is_superuser or "Admin" in assigned_roles:
        permissions = ["*"]  # Universal wildcard scope
    else:
        permissions = get_permissions_for_roles(assigned_roles)

    return {
        "user_id": user.id,
        "email": user.email,
        "roles": assigned_roles,
        "permissions": permissions,
    }
