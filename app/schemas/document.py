import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.models.document import DocumentTypeEnum


# Shared properties
class FinancialDocumentBase(BaseModel):
    title: str
    company_name: str
    document_type: DocumentTypeEnum


# Properties to receive via API on creation (excludes foreign keys and file path)
class FinancialDocumentCreate(FinancialDocumentBase):
    pass


# Properties to receive via API on update
class FinancialDocumentUpdate(BaseModel):
    title: Optional[str] = None
    company_name: Optional[str] = None
    document_type: Optional[DocumentTypeEnum] = None


# Additional properties returned by API (contains system audit values)
class FinancialDocument(FinancialDocumentBase):
    document_id: uuid.UUID
    uploaded_by: int
    file_path: str
    is_deleted: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Schema representing a vector database semantic search match
class FinancialDocumentSearchResult(BaseModel):
    document: FinancialDocument
    score: float
