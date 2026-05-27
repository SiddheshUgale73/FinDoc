import os
import uuid
from typing import Any, Dict, List
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession
from app.api import deps
from app.models.document import DocumentTypeEnum
from app.models.user import User
from app.schemas.document import FinancialDocumentCreate
from app.schemas.rag_search import RAGSearchRequest, RAGSearchResult
from app.services.document_service import document_service
from app.services.rag_service import rag_service


router = APIRouter()

# Upload storage path
UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "uploads",
)


@router.post(
    "/index-document",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(deps.RoleChecker(["Admin", "Financial Analyst"]))],
)
async def index_document_rag(
    background_tasks: BackgroundTasks,
    *,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
    title: str = Form(...),
    company_name: str = Form(...),
    document_type: DocumentTypeEnum = Form(...),
    file: UploadFile = File(...),
) -> Any:
    """Ingest a PDF document and trigger background RAG indexing.

    Validates PDF payloads, registers PG records, and runs PyMuPDF / LangChain / Qdrant
    asynchronously using FastAPI BackgroundTasks.
    """
    # 1. Validate PDF signature
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ingestion failed: Only PDF format files are allowed.",
        )

    try:
        header = await file.read(4)
        await file.seek(0)
        if header != b"%PDF":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ingestion failed: Invalid PDF file signature structure.",
            )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ingestion failed: Unable to scan file headers.",
        )

    # 2. Guarantee storage directory
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    # Save to workspace disk
    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: Could not save physical file: {str(e)}",
        )

    # 3. Create PG metadata entity
    doc_in = FinancialDocumentCreate(
        title=title,
        company_name=company_name,
        document_type=document_type,
    )
    
    # Save base metadata (excludes direct service Qdrant indexing since RAG does a detailed chunked indexing!)
    db_doc = await document_service.create_document(
        db=db, doc_in=doc_in, file_path=file_path, uploaded_by=current_user.id
    )

    # 4. Enqueue background RAG indexing task
    background_tasks.add_task(
        rag_service.index_document_task,
        db_doc.document_id,
        file_path,
        company_name,
        document_type.value,
    )

    return {
        "document_id": db_doc.document_id,
        "title": db_doc.title,
        "company_name": db_doc.company_name,
        "status": "indexing",
        "message": "PDF ingestion successfully registered as a background pipeline task.",
    }


@router.delete(
    "/remove-document/{id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(deps.RoleChecker(["Admin"]))],
)
async def remove_document_rag(
    id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
) -> Any:
    """Soft-delete a document from PG and clear all its text vectors from Qdrant (Admin only)."""
    # Soft delete in Postgres database
    db_doc = await document_service.soft_delete_document(db=db, document_id=id)
    if not db_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or has already been soft-deleted.",
        )

    # Delete chunks from Qdrant RAG store
    rag_service.remove_document_vectors(document_id=id)

    return {
        "status": "success",
        "document_id": id,
        "message": "PostgreSQL document soft-deleted and all vector chunks dropped from Qdrant.",
    }


@router.get("/context/{document_id}", response_model=Dict[str, Any])
async def get_document_context_rag(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """Scroll and retrieve all sequential text chunks stored for a document.

    Clients can only access contexts matching their company name.
    """
    # Verify metadata and access visibility
    db_doc = await document_service.get_document(db=db, document_id=document_id)
    if not db_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or has been soft-deleted.",
        )

    user_role_names = [role.name for role in current_user.roles]
    is_client = (
        "Client" in user_role_names
        and "Admin" not in user_role_names
        and not current_user.is_superuser
    )

    if is_client and db_doc.company_name != current_user.company_name:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not authorized to view document RAG segments.",
        )

    # Scroll chunks sequential payloads
    chunks = rag_service.get_document_chunks(document_id=document_id)

    return {
        "document_id": document_id,
        "title": db_doc.title,
        "company_name": db_doc.company_name,
        "total_chunks": len(chunks),
        "chunks": chunks,
    }


@router.post("/search", response_model=List[RAGSearchResult], status_code=status.HTTP_200_OK)
async def search_rerank_rag(
    *,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
    request: RAGSearchRequest,
) -> Any:
    """Perform a semantic search in Qdrant, rerank with Cross-Encoder, and return the top chunks.

    Secured so Clients only search within their own company name.
    """
    user_role_names = [role.name for role in current_user.roles]
    is_client = (
        "Client" in user_role_names
        and "Admin" not in user_role_names
        and not current_user.is_superuser
    )

    owner_company = current_user.company_name if is_client else None

    # Resolve metadata filters from payload
    filter_company = None
    filter_doc_type = None
    if request.filters:
        filter_company = request.filters.company_name
        filter_doc_type = (
            request.filters.document_type.value
            if request.filters.document_type
            else None
        )

    # Ingest query, retrieve candidates, and execute Cross-Encoder reranking
    results = await rag_service.search_rerank_pipeline(
        db=db,
        query=request.query,
        top_k=request.top_k,
        company_name=filter_company,
        document_type=filter_doc_type,
        owner_company=owner_company,
    )

    return results

