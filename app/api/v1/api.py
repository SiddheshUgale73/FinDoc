from fastapi import APIRouter
from app.api.v1.endpoints import auth, documents, roles, users, rag

api_router = APIRouter()

# Include endpoints routers with clean prefix structure and Swagger tags
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(
    documents.router, prefix="/documents", tags=["Financial Documents"]
)
api_router.include_router(
    roles.router, prefix="/roles", tags=["Role Management"]
)
api_router.include_router(
    users.router, prefix="/users", tags=["User Management"]
)
api_router.include_router(
    rag.router, prefix="/rag", tags=["RAG Processing Pipeline"]
)


