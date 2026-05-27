from typing import Dict, List


class Permission:
    DOCUMENT_CREATE = "document:create"
    DOCUMENT_READ = "document:read"
    DOCUMENT_UPDATE = "document:update"
    DOCUMENT_DELETE = "document:delete"
    DOCUMENT_READ_OWN = "document:read_own"
    ROLE_MANAGE = "role:manage"


class SystemRole:
    ADMIN = "Admin"
    FINANCIAL_ANALYST = "Financial Analyst"
    AUDITOR = "Auditor"
    CLIENT = "Client"


# Direct mapping of roles to their permitted operation scopes
ROLE_PERMISSIONS: Dict[str, List[str]] = {
    SystemRole.ADMIN: [
        Permission.DOCUMENT_CREATE,
        Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE,
        Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_READ_OWN,
        Permission.ROLE_MANAGE,
    ],
    SystemRole.FINANCIAL_ANALYST: [
        Permission.DOCUMENT_CREATE,
        Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE,
    ],
    SystemRole.AUDITOR: [
        Permission.DOCUMENT_READ,
    ],
    SystemRole.CLIENT: [
        Permission.DOCUMENT_READ_OWN,
    ],
}


def get_permissions_for_roles(roles: List[str]) -> List[str]:
    """Aggregates unique permissions assigned across a collection of user roles."""
    permissions = set()
    for role in roles:
        # Check if the role matches our predefined system scopes
        role_perms = ROLE_PERMISSIONS.get(role, [])
        for perm in role_perms:
            permissions.add(perm)
    return sorted(list(permissions))
