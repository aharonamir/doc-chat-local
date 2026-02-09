"""Vector store module using ChromaDB.

Implements persistent vector storage per specs/06_indexing.md.
"""

import chromadb
from chromadb.config import Settings

from app.config import config
from app.chunking import Chunk


class VectorStore:
    """Persistent vector store using ChromaDB."""

    COLLECTION_NAME = "doc_chat_local"

    def __init__(self, persist_path: str | None = None):
        """Initialize the vector store.

        Args:
            persist_path: Path for persistent storage. Uses config default if None.
        """
        self.persist_path = persist_path or str(config.CHROMA_PATH)

        # Initialize ChromaDB client with persistence
        self.client = chromadb.PersistentClient(
            path=self.persist_path,
            settings=Settings(anonymized_telemetry=False),
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(
        self,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> int:
        """Add chunks with embeddings to the vector store.

        Prevents duplicates by using chunk_id as the unique identifier.

        Args:
            chunks: List of Chunk objects.
            embeddings: List of embedding vectors.

        Returns:
            Number of chunks added (excluding duplicates).
        """
        if not chunks:
            return 0

        # Prepare data for upsert
        ids = []
        documents = []
        metadatas = []
        embedding_list = []

        for chunk, embedding in zip(chunks, embeddings):
            chunk_id = chunk.chunk_id
            ids.append(chunk_id)
            documents.append(chunk.content)
            metadatas.append(self._sanitize_metadata(chunk.metadata))
            embedding_list.append(embedding)

        # Upsert to prevent duplicates (per specs/06_indexing.md)
        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embedding_list,
        )

        return len(chunks)

    def _sanitize_metadata(self, metadata: dict) -> dict:
        """Sanitize metadata for ChromaDB compatibility.

        ChromaDB only supports str, int, float, bool values.

        Args:
            metadata: Original metadata dict.

        Returns:
            Sanitized metadata dict.
        """
        sanitized = {}
        for key, value in metadata.items():
            if isinstance(value, (str, int, float, bool)):
                sanitized[key] = value
            elif isinstance(value, list):
                # Convert lists to comma-separated strings
                sanitized[key] = ",".join(str(v) for v in value)
            else:
                sanitized[key] = str(value)
        return sanitized

    def query(
        self,
        query_embedding: list[float],
        top_k: int = config.TOP_K,
        where: dict | None = None,
    ) -> list[dict]:
        """Query the vector store for similar chunks.

        Args:
            query_embedding: Query embedding vector.
            top_k: Number of results to return.
            where: Optional metadata filter.

        Returns:
            List of results with content, metadata, and distance.
        """
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        # Format results
        formatted = []
        if results["ids"] and results["ids"][0]:
            for i, chunk_id in enumerate(results["ids"][0]):
                formatted.append({
                    "chunk_id": chunk_id,
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                })

        return formatted

    def get_stats(self) -> dict:
        """Get statistics about the vector store.

        Returns:
            Dictionary with count and other stats.
        """
        return {
            "total_chunks": self.collection.count(),
            "collection_name": self.COLLECTION_NAME,
            "persist_path": self.persist_path,
        }

    def clear(self) -> None:
        """Clear all data from the collection."""
        self.client.delete_collection(self.COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )


def create_index(
    chunks: list[Chunk],
    embeddings: list[list[float]],
    persist_path: str | None = None,
) -> VectorStore:
    """Create or update an index with chunks.

    Args:
        chunks: List of Chunk objects.
        embeddings: List of embedding vectors.
        persist_path: Optional custom persist path.

    Returns:
        VectorStore instance.
    """
    store = VectorStore(persist_path)
    store.add_chunks(chunks, embeddings)
    return store


def load_index(persist_path: str | None = None) -> VectorStore:
    """Load an existing index.

    Args:
        persist_path: Optional custom persist path.

    Returns:
        VectorStore instance.
    """
    return VectorStore(persist_path)
