import uuid
from datetime import datetime
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.document import DocumentTypeEnum, FinancialDocument
from app.schemas.document import FinancialDocumentCreate, FinancialDocumentUpdate
from app.services.qdrant_service import qdrant_service


class DocumentService:
    """Business logic class for Financial Documents."""

    async def get_document(
        self, db: AsyncSession, document_id: uuid.UUID
    ) -> Optional[FinancialDocument]:
        """Fetch an active financial document by UUID."""
        result = await db.execute(
            select(FinancialDocument).where(
                FinancialDocument.document_id == document_id,
                FinancialDocument.is_deleted == False,
            )
        )
        return result.scalars().first()

    async def get_user_documents(
        self,
        db: AsyncSession,
        owner_company: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[FinancialDocument]:
        """List active documents. If owner_company is provided, filter by company name."""
        query = select(FinancialDocument).where(
            FinancialDocument.is_deleted == False
        )
        if owner_company is not None:
            query = query.where(FinancialDocument.company_name == owner_company)
        
        result = await db.execute(query.offset(skip).limit(limit))
        return list(result.scalars().all())

    async def create_document(
        self,
        db: AsyncSession,
        doc_in: FinancialDocumentCreate,
        file_path: str,
        uploaded_by: int,
    ) -> FinancialDocument:
        """Create a new document, saving metadata in PostgreSQL and indexing in Qdrant."""
        db_doc = FinancialDocument(
            title=doc_in.title,
            company_name=doc_in.company_name,
            document_type=doc_in.document_type,
            file_path=file_path,
            uploaded_by=uploaded_by,
            is_deleted=False,
        )
        db.add(db_doc)
        await db.commit()
        await db.refresh(db_doc)

        # Index the text representation of the document into Qdrant for vector searches
        text_representation = (
            f"Title: {db_doc.title}\n"
            f"Company: {db_doc.company_name}\n"
            f"Type: {db_doc.document_type.value}"
        )
        metadata = {
            "company_name": db_doc.company_name,
            "document_type": db_doc.document_type.value,
            "uploaded_by": uploaded_by,
        }

        # Convert UUID to string for Qdrant compatibility (Qdrant native UUID support)
        try:
            qdrant_service.index_document(
                doc_id=str(db_doc.document_id),
                text_content=text_representation,
                metadata=metadata,
            )
        except Exception as e:
            print(f"Warning: Failed to index in Qdrant: {e}")

        return db_doc

    async def soft_delete_document(
        self, db: AsyncSession, document_id: uuid.UUID
    ) -> Optional[FinancialDocument]:
        """Mark a document as deleted (soft delete) and remove its vector index."""
        result = await db.execute(
            select(FinancialDocument).where(
                FinancialDocument.document_id == document_id,
                FinancialDocument.is_deleted == False,
            )
        )
        db_doc = result.scalars().first()
        
        if db_doc:
            db_doc.is_deleted = True
            db.add(db_doc)
            await db.commit()
            await db.refresh(db_doc)

            # Delete its vector index from Qdrant
            try:
                qdrant_service.delete_document(doc_id=str(db_doc.document_id))
            except Exception as e:
                print(f"Warning: Failed to delete vector index: {e}")
                
            return db_doc
        return None

    async def search_documents_metadata(
        self,
        db: AsyncSession,
        company_name: Optional[str] = None,
        document_type: Optional[DocumentTypeEnum] = None,
        date_start: Optional[datetime] = None,
        date_end: Optional[datetime] = None,
        owner_company: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[FinancialDocument]:
        """SQL-based multi-parameter document search filtering active entries."""
        query = select(FinancialDocument).where(
            FinancialDocument.is_deleted == False
        )

        # Restrict Client access to their own company docs
        if owner_company is not None:
            query = query.where(FinancialDocument.company_name == owner_company)

        # Dynamic parameter filters
        if company_name:
            query = query.where(
                FinancialDocument.company_name.ilike(f"%{company_name}%")
            )
        if document_type:
            query = query.where(FinancialDocument.document_type == document_type)
        if date_start:
            query = query.where(FinancialDocument.created_at >= date_start)
        if date_end:
            query = query.where(FinancialDocument.created_at <= date_end)

        result = await db.execute(query.offset(skip).limit(limit))
        return list(result.scalars().all())


# Single service instance
document_service = DocumentService()
