import uuid
from typing import Optional
from pydantic import BaseModel, Field
from app.models.document import DocumentTypeEnum


class RAGSearchFilter(BaseModel):
    company_name: Optional[str] = None
    document_type: Optional[DocumentTypeEnum] = None


class RAGSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language search query")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of top chunks to return")
    filters: Optional[RAGSearchFilter] = None


class RAGSearchResult(BaseModel):
    chunk_text: str
    document_id: uuid.UUID
    document_title: str
    company_name: str
    relevance_score: float
