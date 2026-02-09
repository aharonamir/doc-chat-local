"""Ingestion modules for doc-chat-local."""

from app.ingestion.docs import DocIngester, Document, ingest_docs
from app.ingestion.github import GitHubIngester, ingest_github

__all__ = ["DocIngester", "GitHubIngester", "Document", "ingest_docs", "ingest_github"]
