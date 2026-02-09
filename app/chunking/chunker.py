"""Chunking module for documents and code.

Implements chunking strategies per specs/05_chunking.md.
"""

import re
from dataclasses import dataclass, field

from app.config import config
from app.ingestion.docs import Document


@dataclass
class Chunk:
    """Represents a chunk of text with metadata."""

    content: str
    metadata: dict = field(default_factory=dict)

    @property
    def chunk_id(self) -> str:
        """Generate a unique chunk ID based on source and position."""
        file_path = self.metadata.get("file_path", "unknown")
        chunk_index = self.metadata.get("chunk_index", 0)
        return f"{file_path}::{chunk_index}"


class Chunker:
    """Chunks documents based on their type."""

    # Approximate characters per token (for estimation)
    CHARS_PER_TOKEN = 4

    def __init__(
        self,
        doc_chunk_size: int = config.DOC_CHUNK_SIZE,
        doc_chunk_overlap: int = config.DOC_CHUNK_OVERLAP,
        code_chunk_size: int = config.CODE_CHUNK_SIZE,
        code_chunk_overlap: int = config.CODE_CHUNK_OVERLAP,
    ):
        """Initialize the chunker.

        Args:
            doc_chunk_size: Max tokens for documentation chunks.
            doc_chunk_overlap: Token overlap for documentation chunks.
            code_chunk_size: Max tokens for code chunks (fallback).
            code_chunk_overlap: Token overlap for code chunks.
        """
        self.doc_chunk_size = doc_chunk_size
        self.doc_chunk_overlap = doc_chunk_overlap
        self.code_chunk_size = code_chunk_size
        self.code_chunk_overlap = code_chunk_overlap

    def chunk(self, document: Document) -> list[Chunk]:
        """Chunk a document based on its type.

        Args:
            document: Document to chunk.

        Returns:
            List of Chunk objects.
        """
        source_type = document.metadata.get("source_type", "doc")
        language = document.metadata.get("language", "")

        if source_type == "repo" and language in ("python", "javascript", "typescript"):
            return self._chunk_code(document)
        else:
            return self._chunk_docs(document)

    def _chunk_docs(self, document: Document) -> list[Chunk]:
        """Chunk documentation by markdown headers.

        Args:
            document: Document to chunk.

        Returns:
            List of Chunk objects.
        """
        content = document.content
        chunks = []

        # Split by markdown headers
        sections = self._split_by_headers(content)

        chunk_index = 0
        for section_title, section_content in sections:
            # If section is too large, split further
            section_chunks = self._split_by_size(
                section_content,
                self.doc_chunk_size,
                self.doc_chunk_overlap,
            )

            for chunk_content in section_chunks:
                if not chunk_content.strip():
                    continue

                metadata = {
                    **document.metadata,
                    "chunk_index": chunk_index,
                    "section": section_title,
                }

                chunks.append(Chunk(content=chunk_content, metadata=metadata))
                chunk_index += 1

        return chunks

    def _chunk_code(self, document: Document) -> list[Chunk]:
        """Chunk code by functions/classes, with fallback to sliding window.

        Args:
            document: Document to chunk.

        Returns:
            List of Chunk objects.
        """
        content = document.content
        language = document.metadata.get("language", "")

        # Try to extract functions and classes
        code_blocks = self._extract_code_blocks(content, language)

        chunks = []
        chunk_index = 0

        if code_blocks:
            for block_name, block_content in code_blocks:
                # If block is too large, split it
                if self._estimate_tokens(block_content) > self.code_chunk_size:
                    sub_chunks = self._split_by_size(
                        block_content,
                        self.code_chunk_size,
                        self.code_chunk_overlap,
                    )
                    for sub_content in sub_chunks:
                        if not sub_content.strip():
                            continue
                        metadata = {
                            **document.metadata,
                            "chunk_index": chunk_index,
                            "code_block": block_name,
                        }
                        chunks.append(Chunk(content=sub_content, metadata=metadata))
                        chunk_index += 1
                else:
                    if not block_content.strip():
                        continue
                    metadata = {
                        **document.metadata,
                        "chunk_index": chunk_index,
                        "code_block": block_name,
                    }
                    chunks.append(Chunk(content=block_content, metadata=metadata))
                    chunk_index += 1
        else:
            # Fallback: sliding window
            window_chunks = self._split_by_size(
                content,
                self.code_chunk_size,
                self.code_chunk_overlap,
            )
            for chunk_content in window_chunks:
                if not chunk_content.strip():
                    continue
                metadata = {
                    **document.metadata,
                    "chunk_index": chunk_index,
                }
                chunks.append(Chunk(content=chunk_content, metadata=metadata))
                chunk_index += 1

        return chunks

    def _split_by_headers(self, content: str) -> list[tuple[str, str]]:
        """Split markdown content by headers.

        Args:
            content: Markdown content.

        Returns:
            List of (header, section_content) tuples.
        """
        # Pattern to match markdown headers
        header_pattern = r"^(#{1,6})\s+(.+)$"
        lines = content.split("\n")

        sections = []
        current_header = ""
        current_content = []

        for line in lines:
            match = re.match(header_pattern, line)
            if match:
                # Save previous section
                if current_content or current_header:
                    sections.append((current_header, "\n".join(current_content)))

                current_header = match.group(2).strip()
                current_content = [line]  # Include the header in content
            else:
                current_content.append(line)

        # Don't forget the last section
        if current_content or current_header:
            sections.append((current_header, "\n".join(current_content)))

        # If no headers found, return whole content as one section
        if not sections:
            sections = [("", content)]

        return sections

    def _extract_code_blocks(
        self, content: str, language: str
    ) -> list[tuple[str, str]]:
        """Extract function and class definitions from code.

        Args:
            content: Source code content.
            language: Programming language.

        Returns:
            List of (block_name, block_content) tuples.
        """
        blocks = []

        if language == "python":
            blocks = self._extract_python_blocks(content)
        elif language in ("javascript", "typescript"):
            blocks = self._extract_js_blocks(content)

        return blocks

    def _extract_python_blocks(self, content: str) -> list[tuple[str, str]]:
        """Extract Python functions and classes.

        Args:
            content: Python source code.

        Returns:
            List of (name, code) tuples.
        """
        blocks = []
        lines = content.split("\n")

        # Pattern for function and class definitions
        def_pattern = r"^(class|def|async\s+def)\s+(\w+)"

        current_block_name = None
        current_block_lines = []
        current_indent = 0

        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.lstrip()

            match = re.match(def_pattern, stripped)
            if match and (not line or line[0] not in " \t" or not current_block_name):
                # Save previous block
                if current_block_name and current_block_lines:
                    blocks.append(
                        (current_block_name, "\n".join(current_block_lines))
                    )

                # Start new block
                block_type = match.group(1)
                block_name = match.group(2)
                current_block_name = f"{block_type.split()[0]} {block_name}"
                current_block_lines = [line]
                current_indent = len(line) - len(stripped)
            elif current_block_name:
                # Check if we're still in the block (indented or empty line)
                if not stripped:
                    current_block_lines.append(line)
                elif line.startswith(" " * (current_indent + 1)) or line.startswith(
                    "\t" * (current_indent // 4 + 1) if current_indent else "\t"
                ):
                    current_block_lines.append(line)
                else:
                    # Check if this is a new top-level definition
                    new_match = re.match(def_pattern, stripped)
                    if new_match and (not line[0] in " \t"):
                        # Save current block and start new one
                        blocks.append(
                            (current_block_name, "\n".join(current_block_lines))
                        )
                        block_type = new_match.group(1)
                        block_name = new_match.group(2)
                        current_block_name = f"{block_type.split()[0]} {block_name}"
                        current_block_lines = [line]
                        current_indent = 0
                    else:
                        current_block_lines.append(line)

            i += 1

        # Save last block
        if current_block_name and current_block_lines:
            blocks.append((current_block_name, "\n".join(current_block_lines)))

        return blocks

    def _extract_js_blocks(self, content: str) -> list[tuple[str, str]]:
        """Extract JavaScript/TypeScript functions and classes.

        Uses a simple heuristic based on braces.

        Args:
            content: JS/TS source code.

        Returns:
            List of (name, code) tuples.
        """
        blocks = []

        # Pattern for function and class definitions
        patterns = [
            r"(function\s+(\w+)\s*\([^)]*\)\s*\{)",
            r"(class\s+(\w+)[^{]*\{)",
            r"(const\s+(\w+)\s*=\s*(?:async\s+)?(?:function|\([^)]*\)\s*=>)\s*[{]?)",
            r"((?:export\s+)?(?:async\s+)?function\s+(\w+))",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, content, re.MULTILINE):
                start = match.start()
                name = match.group(2) if match.lastindex >= 2 else "anonymous"

                # Find the matching closing brace
                brace_count = 0
                in_string = False
                string_char = None
                end = start

                for i, char in enumerate(content[start:], start):
                    if in_string:
                        if char == string_char and content[i - 1] != "\\":
                            in_string = False
                    elif char in "\"'`":
                        in_string = True
                        string_char = char
                    elif char == "{":
                        brace_count += 1
                    elif char == "}":
                        brace_count -= 1
                        if brace_count == 0:
                            end = i + 1
                            break

                if end > start:
                    block_content = content[start:end]
                    blocks.append((f"function {name}", block_content))

        return blocks

    def _split_by_size(
        self, content: str, max_tokens: int, overlap_tokens: int
    ) -> list[str]:
        """Split content by token size with overlap.

        Args:
            content: Content to split.
            max_tokens: Maximum tokens per chunk.
            overlap_tokens: Token overlap between chunks.

        Returns:
            List of content chunks.
        """
        max_chars = max_tokens * self.CHARS_PER_TOKEN
        overlap_chars = overlap_tokens * self.CHARS_PER_TOKEN

        if len(content) <= max_chars:
            return [content]

        chunks = []
        start = 0

        while start < len(content):
            end = start + max_chars

            # Try to break at a natural boundary (newline, period, space)
            if end < len(content):
                # Look for newline first
                newline_pos = content.rfind("\n", start, end)
                if newline_pos > start + max_chars // 2:
                    end = newline_pos + 1
                else:
                    # Look for period or space
                    for sep in (". ", " "):
                        sep_pos = content.rfind(sep, start, end)
                        if sep_pos > start + max_chars // 2:
                            end = sep_pos + len(sep)
                            break

            chunks.append(content[start:end])
            start = end - overlap_chars

            # Avoid infinite loop
            if start >= len(content) - overlap_chars:
                break

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count for text.

        Args:
            text: Text to estimate.

        Returns:
            Estimated token count.
        """
        return len(text) // self.CHARS_PER_TOKEN


def chunk_documents(documents: list[Document]) -> list[Chunk]:
    """Convenience function to chunk a list of documents.

    Args:
        documents: List of Document objects.

    Returns:
        List of Chunk objects.
    """
    chunker = Chunker()
    chunks = []

    for doc in documents:
        chunks.extend(chunker.chunk(doc))

    return chunks
