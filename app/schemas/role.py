from typing import Optional
from pydantic import BaseModel, ConfigDict


# Shared properties
class RoleBase(BaseModel):
    name: str  # e.g., "Admin", "Financial Analyst"
    description: Optional[str] = None


# Schema for creating a role in DB
class RoleCreate(RoleBase):
    pass


# Schema for returning role details
class Role(RoleBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# Schema to assign a specific role to a user
class UserRoleAssign(BaseModel):
    user_id: int
    role_name: str
