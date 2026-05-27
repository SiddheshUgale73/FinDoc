from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from app.api.v1.api import api_router
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.role import Role
from app.services.qdrant_service import qdrant_service


async def seed_roles() -> None:
    """Helper to seed standard system roles if they are missing from PG."""
    async with SessionLocal() as db:
        system_roles = ["Admin", "Financial Analyst", "Auditor", "Client"]
        for name in system_roles:
            result = await db.execute(select(Role).where(Role.name == name))
            role = result.scalars().first()
            if not role:
                db.add(
                    Role(
                        name=name,
                        description=f"System pre-defined {name} role",
                    )
                )
        await db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Context manager executing startup and shutdown logic."""
    print(f"Starting up {settings.PROJECT_NAME}...")

    # Initialize the Qdrant collections on backend launch
    qdrant_service.init_collection()

    # Seed core roles in the Postgres database
    try:
        await seed_roles()
        print("PG: Successfully validated system roles seeding.")
    except Exception as e:
        print(f"PG Warning: Could not complete roles seeding: {e}")

    yield

    print(f"Shutting down {settings.PROJECT_NAME}...")



# Create FastAPI application
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Vector search enabled Financial Document Management System API",
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS Middleware (allows integrations with UI frontends)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production setups
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register central router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["System Health"])
async def health_check() -> dict:
    """System health check endpoint."""
    return {
        "status": "online",
        "project": settings.PROJECT_NAME,
        "version": "1.0.0",
    }
