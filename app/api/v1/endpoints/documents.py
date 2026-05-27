import os
import uuid
from datetime import datetime
from typing import Any, List, Optional
from fastapi import (
    APIRouter,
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
from app.schemas.document import (
    FinancialDocument as DocumentSchema,
    FinancialDocumentCreate,
)
from app.services.document_service import document_service

router = APIRouter()

# Local upload directory path
UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "uploads",
)


@router.post(
    "/upload",
    response_model=DocumentSchema,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(deps.RoleChecker(["Admin", "Financial Analyst"]))],
)
async def upload_document(
    *,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
    title: str = Form(...),
    company_name: str = Form(...),
    document_type: DocumentTypeEnum = Form(...),
    file: UploadFile = File(...),
) -> Any:
    """Upload a new financial document file (restricted to Admin and Analysts).

    Strictly validates that the uploaded file is a PDF, saves it on disk,
    stores metadata in Postgres, and triggers Qdrant indexing.
    """
    # 1. Strict MIME type validation
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload failed: Only PDF files are permitted.",
        )

    # Peeking at file headers to verify PDF signatures (PDF magic bytes: %PDF)
    try:
        header = await file.read(4)
        await file.seek(0)  # Reset pointer to start
        if header != b"%PDF":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Upload failed: The file signature does not match a valid PDF.",
            )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload failed: Could not read file headers.",
        )

    # Ensure local directory exists
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # Sanitize and compile filename with unique UUID prefix to prevent collisions
    filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    # Save physical file to disk
    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not save file upload: {str(e)}",
        )

    # Assemble creation payload
    doc_in = FinancialDocumentCreate(
        title=title,
        company_name=company_name,
        document_type=document_type,
    )

    # Persist metadata in DB and trigger Qdrant indexing
    db_doc = await document_service.create_document(
        db=db, doc_in=doc_in, file_path=file_path, uploaded_by=current_user.id
    )

    return db_doc


@router.get("/", response_model=List[DocumentSchema])
async def list_documents(
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """Retrieve financial documents with role-based pagination visibility.

    Clients can only see documents that match their company name.
    Admins, Analysts, and Auditors can view all system documents.
    """
    user_role_names = [role.name for role in current_user.roles]
    
    # Check if user is standard Client
    is_client = (
        "Client" in user_role_names
        and "Admin" not in user_role_names
        and not current_user.is_superuser
    )
    
    owner_company = current_user.company_name if is_client else None

    return await document_service.get_user_documents(
        db=db, owner_company=owner_company, skip=skip, limit=limit
    )


@router.get("/search", response_model=List[DocumentSchema])
async def search_documents(
    *,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
    company_name: Optional[str] = None,
    document_type: Optional[DocumentTypeEnum] = None,
    date_start: Optional[datetime] = None,
    date_end: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """SQL-based multi-parameter metadata document search (paginated).

    Clients search results are restricted solely to their company name.
    """
    user_role_names = [role.name for role in current_user.roles]
    is_client = (
        "Client" in user_role_names
        and "Admin" not in user_role_names
        and not current_user.is_superuser
    )
    
    owner_company = current_user.company_name if is_client else None

    return await document_service.search_documents_metadata(
        db=db,
        company_name=company_name,
        document_type=document_type,
        date_start=date_start,
        date_end=date_end,
        owner_company=owner_company,
        skip=skip,
        limit=limit,
    )


@router.get("/{document_id}", response_model=DocumentSchema)
async def read_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """Retrieve details of a specific financial document by UUID.

    Clients can only fetch details if the document matches their company name.
    """
    db_doc = await document_service.get_document(db=db, document_id=document_id)
    if not db_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or has been deleted.",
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
            detail="Access denied: You are not authorized to view this document.",
        )
        
    return db_doc


@router.delete(
    "/{document_id}",
    response_model=DocumentSchema,
    dependencies=[Depends(deps.RoleChecker(["Admin"]))],
)
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
) -> Any:
    """Soft delete a financial document (restricted to Admin only).

    Sets the is_deleted flag to True and deletes vector references.
    """
    db_doc = await document_service.soft_delete_document(
        db=db, document_id=document_id
    )
    if not db_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or has already been soft-deleted.",
        )
        
    return db_doc
