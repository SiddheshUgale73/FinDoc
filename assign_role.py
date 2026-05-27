import asyncio
import sys
from sqlalchemy import select
from app.core.database import SessionLocal
from app.models.user import User
from app.models.role import Role
from app.models.document import FinancialDocument

async def assign_role(email: str, role_name: str):
    print(f"Connecting to database to assign role '{role_name}' to '{email}'...")
    async with SessionLocal() as db:
        # Check if user exists
        user_query = await db.execute(select(User).where(User.email == email))
        user = user_query.scalars().first()
        if not user:
            print(f"Error: User with email '{email}' not found.")
            # Print existing users to help
            all_users_query = await db.execute(select(User))
            users = all_users_query.scalars().all()
            if users:
                print("Available users in database:")
                for u in users:
                    print(f" - {u.email} (Current roles: {[r.name for r in u.roles]})")
            else:
                print("No users registered in the database yet. Please register a user on the frontend or Swagger API first.")
            return

        # Check if role exists
        role_query = await db.execute(select(Role).where(Role.name == role_name))
        role = role_query.scalars().first()
        if not role:
            print(f"Error: Role '{role_name}' not found.")
            # Print existing roles
            all_roles_query = await db.execute(select(Role))
            roles = all_roles_query.scalars().all()
            print("Available roles in database:")
            for r in roles:
                print(f" - {r.name}")
            return

        # Check if user already has the role
        if role in user.roles:
            print(f"User '{email}' already has the role '{role_name}'.")
            return

        # Add the role
        user.roles.append(role)
        db.add(user)
        await db.commit()
        print(f"Success! Role '{role_name}' has been successfully mapped to user '{email}'.")
        print(f"Current roles for {email}: {[r.name for r in user.roles]}")

if __name__ == "__main__":
    if len(sys.argv) >= 3:
        email = sys.argv[1]
        role_name = sys.argv[2]
    else:
        print("Usage: python assign_role.py <email> <role_name>")
        print("Example: python assign_role.py analyst@example.com \"Financial Analyst\"")
        print("\nNo arguments provided. Falling back to defaults:")
        email = input("Enter user email [default: analyst@example.com]: ").strip() or "analyst@example.com"
        role_name = input("Enter role name [default: Financial Analyst]: ").strip() or "Financial Analyst"

    asyncio.run(assign_role(email, role_name))
