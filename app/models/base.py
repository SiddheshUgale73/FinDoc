# Import all models here so that Base.metadata has them registered.
# This is crucial for Alembic autogenerate migrations to function.
from app.core.database import Base  # noqa
from app.models.user import User  # noqa
from app.models.document import FinancialDocument  # noqa
from app.models.role import Role  # noqa

