"""Configuration module for doc-chat-local.

Loads environment variables per specs/03_tech_stack.md.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env file from project root
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    # API Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")

    # Model settings
    LLM_MODEL: str = os.getenv("LLM_MODEL", "qwen-plus")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-v2")
    BASE_URL: str = os.getenv("OPENAI_BASE_URL", "")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/api/v1")

    # Storage paths
    CHROMA_PATH: Path = Path(os.getenv("CHROMA_PATH", "./storage/chroma"))

    # Ingestion settings (per specs/04_ingestion.md)
    DOC_EXTENSIONS: tuple = (".md", ".txt", ".html")
    CODE_EXTENSIONS: tuple = (".py", ".js", ".ts", ".md")
    IGNORE_DIRS: tuple = (".git", "node_modules", ".venv", "dist", "build")

    # Chunking settings (per specs/05_chunking.md)
    DOC_CHUNK_SIZE: int = 500  # tokens
    DOC_CHUNK_OVERLAP: int = 50  # tokens
    CODE_CHUNK_SIZE: int = 400  # tokens
    CODE_CHUNK_OVERLAP: int = 50  # tokens

    # Query settings (per specs/07_query_engine.md)
    TOP_K: int = 5

    # Memory settings (per specs/10_memory.md)
    MAX_MEMORY_TURNS: int = 5

    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration values.

        Returns:
            List of validation error messages. Empty if valid.
        """
        errors = []

        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY is required")

        return errors

    @classmethod
    def ensure_directories(cls) -> None:
        """Create required directories if they don't exist."""
        cls.CHROMA_PATH.mkdir(parents=True, exist_ok=True)


# Singleton instance
config = Config()
