"""Documentation ingestion module.

Handles ingestion of .md, .txt, and .html files per specs/04_ingestion.md.
"""

import re
from pathlib import Path
from dataclasses import dataclass, field

from app.config import config


@dataclass
class Document:
    """Represents an ingested document."""

    content: str
    metadata: dict = field(default_factory=dict)

    @property
    def file_path(self) -> str:
        return self.metadata.get("file_path", "")

    @property
    def source_type(self) -> str:
        return self.metadata.get("source_type", "")


class DocIngester:
    """Ingests documentation files (.md, .txt, .html)."""

    def __init__(self, base_path: Path | str):
        """Initialize the ingester.

        Args:
            base_path: Root directory to ingest documents from.
        """
        self.base_path = Path(base_path)

    def ingest(self) -> list[Document]:
        """Ingest all supported documents from the base path.

        Returns:
            List of Document objects with content and metadata.
        """
        documents = []

        for ext in config.DOC_EXTENSIONS:
            for file_path in self.base_path.rglob(f"*{ext}"):
                # Skip ignored directories
                if self._should_ignore(file_path):
                    continue

                doc = self._load_file(file_path)
                if doc:
                    documents.append(doc)

        return documents

    def _should_ignore(self, file_path: Path) -> bool:
        """Check if file should be ignored based on config.IGNORE_DIRS."""
        for part in file_path.parts:
            if part in config.IGNORE_DIRS:
                return True
        return False

    def _load_file(self, file_path: Path) -> Document | None:
        """Load a single file and create a Document.

        Args:
            file_path: Path to the file to load.

        Returns:
            Document object or None if file couldn't be loaded.
        """
        try:
            content = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(f"Warning: Could not read {file_path}: {e}")
            return None

        # Get relative path from base for cleaner metadata
        try:
            relative_path = file_path.relative_to(self.base_path)
        except ValueError:
            relative_path = file_path

        # Extract section headers for markdown files
        sections = []
        if file_path.suffix == ".md":
            sections = self._extract_markdown_headers(content)

        metadata = {
            "source_type": "doc",
            "file_path": str(relative_path),
            "file_name": file_path.name,
            "file_extension": file_path.suffix,
        }

        if sections:
            metadata["sections"] = sections

        return Document(content=content, metadata=metadata)

    def _extract_markdown_headers(self, content: str) -> list[str]:
        """Extract markdown headers from content.

        Args:
            content: Markdown content.

        Returns:
            List of header strings.
        """
        header_pattern = r"^(#{1,6})\s+(.+)$"
        headers = []

        for line in content.split("\n"):
            match = re.match(header_pattern, line)
            if match:
                level = len(match.group(1))
                text = match.group(2).strip()
                headers.append(f"{'#' * level} {text}")

        return headers


def ingest_docs(path: Path | str) -> list[Document]:
    """Convenience function to ingest documents from a path.

    Args:
        path: Directory path to ingest from.

    Returns:
        List of Document objects.
    """
    ingester = DocIngester(path)
    return ingester.ingest()
