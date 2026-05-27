from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

# Create async engine with thread concessions for SQLite
engine = create_async_engine(
    settings.ASYNC_DATABASE_URI,
    connect_args=(
        {"check_same_thread": False}
        if settings.ASYNC_DATABASE_URI.startswith("sqlite")
        else {}
    ),
    echo=False,
    future=True,
)


# Async session factory
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


# Base class for SQLAlchemy declarative models
class Base(DeclarativeBase):
    pass
