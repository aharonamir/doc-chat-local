"""Embeddings module for generating vector embeddings.

Uses OpenAI embeddings per specs/03_tech_stack.md.
"""

from openai import OpenAI

from app.config import config
from app.chunking import Chunk


class EmbeddingGenerator:
    """Generates embeddings using OpenAI API."""

    def __init__(self, model: str | None = None, api_key: str | None = None):
        """Initialize the embedding generator.

        Args:
            model: Embedding model to use. Defaults to config value.
            api_key: Qwen API key. Defaults to config value.
        """
        self.model = model or config.EMBEDDING_MODEL
        self.client = OpenAI(api_key=api_key or config.LLM_API_KEY,
                             base_url=config.LLM_BASE_URL)
        print(f'Qwen embedding model: {self.model}')


    def generate(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts.

        Args:
            texts: List of text strings to embed.

        Returns:
            List of embedding vectors.
        """
        if not texts:
            return []

        # OpenAI API has a limit on batch size, process in batches
        batch_size = 100
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            response = self.client.embeddings.create(
                model=self.model,
                input=batch,
            )
            batch_embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(batch_embeddings)

        return all_embeddings

    def generate_single(self, text: str) -> list[float]:
        """Generate embedding for a single text.

        Args:
            text: Text string to embed.

        Returns:
            Embedding vector.
        """
        embeddings = self.generate([text])
        return embeddings[0] if embeddings else []


def embed_chunks(chunks: list[Chunk]) -> list[list[float]]:
    """Convenience function to embed a list of chunks.

    Args:
        chunks: List of Chunk objects.

    Returns:
        List of embedding vectors.
    """
    generator = EmbeddingGenerator()
    texts = [chunk.content for chunk in chunks]
    return generator.generate(texts)


def embed_query(query: str) -> list[float]:
    """Convenience function to embed a query.

    Args:
        query: Query string.

    Returns:
        Embedding vector.
    """
    generator = EmbeddingGenerator()
    return generator.generate_single(query)
