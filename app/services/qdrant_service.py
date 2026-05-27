import hashlib
import random
from typing import Any, Dict, List
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from app.core.config import settings


class QdrantService:
    """Service to interact with the Qdrant Vector Database."""

    def __init__(self) -> None:
        self.client: Optional[QdrantClient] = None
        self.collection_name = "financial_documents"
        self.vector_size = 128  # Lightweight dimension for rapid execution

    def get_client(self) -> QdrantClient:
        """Lazy loader for Qdrant client connection with local fallback."""
        if self.client is None:
            try:
                # Try connection to Qdrant server
                client = QdrantClient(url=settings.QDRANT_URL, timeout=2.0)
                # Test connectivity
                client.get_collections()
                self.client = client
                print(f"Qdrant: Connected successfully to remote server at {settings.QDRANT_URL}")
            except Exception as e:
                print(f"Qdrant Warning: Remote server at {settings.QDRANT_URL} not available ({e}).")
                print("Qdrant: Falling back to local persistent storage client ('qdrant_storage')...")
                self.client = QdrantClient(path="qdrant_storage")
        return self.client

    def init_collection(self) -> None:
        """Create the financial_documents collection if it doesn't exist yet."""
        try:
            client = self.get_client()
            collections = client.get_collections().collections
            collection_names = [c.name for c in collections]

            if self.collection_name not in collection_names:
                client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size, distance=Distance.COSINE
                    ),
                )
                print(f"Qdrant: Created collection '{self.collection_name}'")
        except Exception as e:
            # Graceful warning so backend API doesn't crash on start if Qdrant is still initializing
            print(
                f"Qdrant Warning: Could not initialize collection: {e}. "
                f"Make sure Qdrant is running at {settings.QDRANT_URL}"
            )

    def _generate_mock_embedding(self, text: str) -> List[float]:
        """Generates a deterministic pseudo-embedding based on text.

        In production, replace this with SentenceTransformers, OpenAI Embeddings,
        or Vertex AI.
        """
        # Create deterministic seed from hash of the text
        seed = int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) % (2**32)
        rng = random.Random(seed)

        # Return a normalized vector of vector_size
        vector = [rng.gauss(0, 1) for _ in range(self.vector_size)]
        norm = sum(x**2 for x in vector) ** 0.5
        return (
            [x / norm for x in vector] if norm > 0 else [0.0] * self.vector_size
        )

    def index_document(
        self, doc_id: int, text_content: str, metadata: Dict[str, Any]
    ) -> None:
        """Uploads a document embedding and metadata properties to Qdrant."""
        try:
            client = self.get_client()
            self.init_collection()  # Assure collection existence

            vector = self._generate_mock_embedding(text_content)

            payload = {
                "doc_id": doc_id,
                "text": text_content,
                **metadata,
            }

            # Upsert into Qdrant vector index
            client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(id=doc_id, vector=vector, payload=payload)
                ],
            )
            print(f"Qdrant: Successfully indexed document ID {doc_id}")
        except Exception as e:
            print(f"Qdrant Error: Failed to index document ID {doc_id}: {e}")

    def delete_document(self, doc_id: int) -> None:
        """Removes a document from the Qdrant vector database."""
        try:
            client = self.get_client()
            client.delete(
                collection_name=self.collection_name,
                points_selector=[doc_id],
            )
            print(f"Qdrant: Deleted document ID {doc_id} from vector store")
        except Exception as e:
            print(f"Qdrant Error: Failed to delete document ID {doc_id}: {e}")

    def search_documents(
        self, query_text: str, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Queries the vector database for text inputs similar to query_text."""
        try:
            client = self.get_client()
            self.init_collection()  # Ensure index existence

            query_vector = self._generate_mock_embedding(query_text)

            results = client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=limit,
            )

            matches = []
            for hit in results:
                matches.append(
                    {
                        "doc_id": hit.payload.get("doc_id"),
                        "score": hit.score,
                        "text": hit.payload.get("text"),
                    }
                )
            return matches
        except Exception as e:
            print(f"Qdrant Error: Query search failed: {e}")
            return []


# Single service instance
qdrant_service = QdrantService()
