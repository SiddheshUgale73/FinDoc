import uuid
from typing import Any, Dict, List, Optional
from qdrant_client.models import FieldCondition, Filter, MatchValue
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.document import FinancialDocument
from app.services.qdrant_service import qdrant_service


class RAGService:
    """Service to handle Retrieval-Augmented Generation (RAG) indexing pipeline."""

    def __init__(self) -> None:
        self._model = None
        self._cross_encoder = None
        self.collection_name = "financial_docs"
        self.vector_size = 384  # Dimension of the 'all-MiniLM-L6-v2' model

    def get_model(self):
        """Lazy loader for SentenceTransformer to prevent boot lag on ASGI startup."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            print("RAG: Lazy-loading SentenceTransformer model 'all-MiniLM-L6-v2'...")
            self._model = SentenceTransformer("all-MiniLM-L6-v2")
            print("RAG: Model loaded successfully!")
        return self._model

    def get_cross_encoder(self):
        """Lazy loader for CrossEncoder to prevent boot lag on ASGI startup."""
        if self._cross_encoder is None:
            from sentence_transformers import CrossEncoder
            print(
                "RAG: Lazy-loading CrossEncoder model 'cross-encoder/ms-marco-MiniLM-L-6-v2'..."
            )
            self._cross_encoder = CrossEncoder(
                "cross-encoder/ms-marco-MiniLM-L-6-v2"
            )
            print("RAG: CrossEncoder loaded successfully!")
        return self._cross_encoder

    def init_collection(self) -> None:
        """Create the financial_docs collection in Qdrant if it is missing."""
        try:
            client = qdrant_service.get_client()
            collections = client.get_collections().collections
            collection_names = [c.name for c in collections]

            if self.collection_name not in collection_names:
                from qdrant_client.models import Distance, VectorParams
                client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size, distance=Distance.COSINE
                    ),
                )
                print(f"Qdrant RAG: Created collection '{self.collection_name}'")
        except Exception as e:
            print(f"Qdrant RAG Warning: Could not initialize RAG collection: {e}")

    def extract_text_from_pdf(self, file_path: str) -> str:
        """Parse raw text page-by-page from a PDF using PyMuPDF (fitz)."""
        import fitz  # PyMuPDF
        full_text = ""
        try:
            with fitz.open(file_path) as doc:
                for page in doc:
                    full_text += page.get_text() + "\n"
        except Exception as e:
            print(f"PyMuPDF Error: Failed to extract text from PDF: {e}")
            raise e
        return full_text

    def split_text_into_chunks(self, text: str) -> List[str]:
        """Chunk plain text into 500-character segments with 50 character overlap."""
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            length_function=len,
        )
        return splitter.split_text(text)

    def index_document_task(
        self,
        document_id: uuid.UUID,
        file_path: str,
        company_name: str,
        document_type: str,
    ) -> None:
        """Worker executing PDF extraction, text splitting, embedding generation, and Qdrant upserts."""
        print(f"RAG Background Task: Ingesting document UUID {document_id}...")
        try:
            # 1. Ensure target collection exists
            self.init_collection()

            # 2. Extract plain text
            text = self.extract_text_from_pdf(file_path)
            if not text.strip():
                print(
                    f"RAG Background Task: No indexable text extracted from PDF {document_id}. Ingestion aborted."
                )
                return

            # 3. Semantic Splitting
            chunks = self.split_text_into_chunks(text)
            print(
                f"RAG Background Task: Semantic splits generated. Total chunks: {len(chunks)}"
            )

            # 4. Generate embeddings and compile Points
            model = self.get_model()
            client = qdrant_service.get_client()

            from qdrant_client.models import PointStruct

            points = []
            for i, chunk in enumerate(chunks):
                # Generate vector
                embedding = model.encode(chunk).tolist()

                # Generate a reproducible unique UUID for each point index using namespace UUID
                point_id = uuid.uuid5(document_id, f"chunk_{i}")

                # Compile metadata payload
                payload = {
                    "document_id": str(document_id),
                    "chunk_index": i,
                    "text": chunk,
                    "company_name": company_name,
                    "document_type": document_type,
                }

                points.append(
                    PointStruct(
                        id=str(point_id), vector=embedding, payload=payload
                    )
                )

            # 5. Batch upsert vectors into Qdrant RAG store
            client.upsert(collection_name=self.collection_name, points=points)
            print(
                f"RAG Background Task: Ingestion complete. Indexed {len(points)} chunks for document UUID {document_id}."
            )

        except Exception as e:
            print(
                f"RAG Background Task Error: Ingestion failed for document UUID {document_id}: {e}"
            )

    def remove_document_vectors(self, document_id: uuid.UUID) -> None:
        """Cleans up all text chunk points mapped to document_id in Qdrant."""
        try:
            client = qdrant_service.get_client()
            self.init_collection()

            client.delete(
                collection_name=self.collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchValue(value=str(document_id)),
                        )
                    ]
                ),
            )
            print(
                f"Qdrant RAG: Successfully dropped all chunk vectors for document UUID {document_id}."
            )
        except Exception as e:
            print(
                f"Qdrant RAG Error: Failed to drop vectors for document UUID {document_id}: {e}"
            )

    def get_document_chunks(self, document_id: uuid.UUID) -> List[Dict[str, Any]]:
        """Scrolls and retrieves all sequential metadata text chunks matching document_id."""
        try:
            client = qdrant_service.get_client()
            self.init_collection()

            # Fetch up to 1000 chunks (supports very large reports)
            results, _ = client.scroll(
                collection_name=self.collection_name,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchValue(value=str(document_id)),
                        )
                    ]
                ),
                limit=1000,
                with_payload=True,
                with_vectors=False,
            )

            chunks = [point.payload for point in results]
            
            # Sort by chunk_index to output text chunks in their sequential natural reading order
            chunks.sort(key=lambda x: x.get("chunk_index", 0))
            return chunks

        except Exception as e:
            print(
                f"Qdrant RAG Error: Scroll failed for document UUID {document_id}: {e}"
            )
            return []

    async def search_rerank_pipeline(
        self,
        db: AsyncSession,
        query: str,
        top_k: int = 5,
        company_name: Optional[str] = None,
        document_type: Optional[str] = None,
        owner_company: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Ingests a query string, retrieves top 20 candidate chunks, and reranks them to 5.

        Employs Qdrant match filters, batch PostgreSQL metadata lookups, and local
        Cross-Encoder evaluation.
        """
        # 1. Embed search query using same bi-encoder model
        bi_encoder = self.get_model()
        query_vector = bi_encoder.encode(query).tolist()

        # 2. Formulate Qdrant filters
        conditions = []
        
        # Lock standard Client accounts to their own company name
        if owner_company is not None:
            conditions.append(
                FieldCondition(
                    key="company_name", match=MatchValue(value=owner_company)
                )
            )
        else:
            # Otherwise apply requested search filter
            if company_name:
                conditions.append(
                    FieldCondition(
                        key="company_name",
                        match=MatchValue(value=company_name),
                    )
                )

        if document_type:
            conditions.append(
                FieldCondition(
                    key="document_type", match=MatchValue(value=document_type)
                )
            )

        qdrant_filter = Filter(must=conditions) if conditions else None

        # 3. Retrieve up to 20 candidates from Qdrant vector index
        client = qdrant_service.get_client()
        self.init_collection()

        candidates = client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            query_filter=qdrant_filter,
            limit=20,
            with_payload=True,
        )

        if not candidates:
            return []

        # 4. Bulk fetch document titles from Postgres (avoids N+1 query loops)
        doc_uuids = list(
            set(
                [
                    uuid.UUID(hit.payload["document_id"])
                    for hit in candidates
                    if "document_id" in hit.payload
                ]
            )
        )
        
        result = await db.execute(
            select(FinancialDocument).where(
                FinancialDocument.document_id.in_(doc_uuids)
            )
        )
        documents = result.scalars().all()
        title_map = {doc.document_id: doc.title for doc in documents}

        # 5. Formulate evaluation pairs for MS-MARCO Cross-Encoder
        pairs = []
        valid_candidates = []
        cross_encoder = self.get_cross_encoder()

        for hit in candidates:
            payload = hit.payload
            doc_id_str = payload.get("document_id")
            if not doc_id_str:
                continue

            doc_uuid = uuid.UUID(doc_id_str)
            # Only include if the document is active in PG database
            if doc_uuid in title_map:
                chunk_text = payload.get("text", "")
                pairs.append((query, chunk_text))
                valid_candidates.append(hit)

        if not pairs:
            return []

        # Evaluate score predictions using local Cross-Encoder
        scores = cross_encoder.predict(pairs)

        # 6. Format and merge results
        reranked_results = []
        for score, hit in zip(scores, valid_candidates):
            payload = hit.payload
            doc_uuid = uuid.UUID(payload["document_id"])
            reranked_results.append(
                {
                    "chunk_text": payload.get("text", ""),
                    "document_id": doc_uuid,
                    "document_title": title_map[doc_uuid],
                    "company_name": payload.get("company_name", ""),
                    "relevance_score": float(score),
                }
            )

        # Sort descending by relevance score
        reranked_results.sort(key=lambda x: x["relevance_score"], reverse=True)

        # Return top_k (capped to 5 chunks)
        return reranked_results[:top_k]


# Single service instance
rag_service = RAGService()
