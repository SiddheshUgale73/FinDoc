from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api import deps
from app.models.role import Role as RoleModel
from app.models.user import User as UserModel
from app.schemas.role import Role as RoleSchema, RoleCreate, UserRoleAssign

router = APIRouter()


@router.post(
    "/create",
    response_model=RoleSchema,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(deps.RoleChecker(["Admin"]))],
)
async def create_role(
    *,
    db: AsyncSession = Depends(deps.get_db),
    role_in: RoleCreate,
) -> Any:
    """Create a new role entry in the database (secured to Admin role only)."""
    # Check if a role with that name already exists
    result = await db.execute(
        select(RoleModel).where(RoleModel.name == role_in.name)
    )
    existing_role = result.scalars().first()
    if existing_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role '{role_in.name}' already exists in the system.",
        )

    db_role = RoleModel(name=role_in.name, description=role_in.description)
    db.add(db_role)
    await db.commit()
    await db.refresh(db_role)

    return db_role


@router.post(
    "/assign-role",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(deps.RoleChecker(["Admin"]))],
)
async def assign_role_to_user(
    *,
    db: AsyncSession = Depends(deps.get_db),
    assignment: UserRoleAssign,
) -> Any:
    """Assign a role to a user (secured to Admin role only)."""
    # Verify user exists
    user_result = await db.execute(
        select(UserModel).where(UserModel.id == assignment.user_id)
    )
    user = user_result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {assignment.user_id} not found.",
        )

    # Verify role exists
    role_result = await db.execute(
        select(RoleModel).where(RoleModel.name == assignment.role_name)
    )
    role = role_result.scalars().first()
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role '{assignment.role_name}' not found.",
        )

    # Check if role is already assigned to the user
    if role in user.roles:
        return {
            "status": "success",
            "message": f"Role '{assignment.role_name}' is already assigned to user {user.email}.",
        }

    # Assign role
    user.roles.append(role)
    db.add(user)
    await db.commit()

    return {
        "status": "success",
        "message": f"Role '{assignment.role_name}' successfully assigned to user {user.email}.",
    }
