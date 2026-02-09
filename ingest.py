#!/usr/bin/env python
"""Ingestion script for doc-chat-local.

Usage:
    python ingest.py --docs ./data/docs
    python ingest.py --repo https://github.com/owner/repo
    python ingest.py --docs ./data/docs --repo https://github.com/owner/repo
"""

import argparse
from pathlib import Path

from app.config import Config
from app.ingestion import ingest_docs, ingest_github, Document
from app.chunking import chunk_documents
from app.indexing import VectorStore, embed_chunks


def main():
    parser = argparse.ArgumentParser(description="Ingest documents and repositories")
    parser.add_argument("--docs", type=str, help="Path to documentation directory")
    parser.add_argument("--repo", type=str, help="GitHub repository URL")
    parser.add_argument("--clear", action="store_true", help="Clear existing index first")

    args = parser.parse_args()

    if not args.docs and not args.repo:
        parser.error("At least one of --docs or --repo is required")

    # Validate config
    errors = Config.validate()
    if errors:
        print("Configuration errors:")
        for error in errors:
            print(f"  - {error}")
        return 1

    # Ensure storage directories exist
    Config.ensure_directories()

    # Initialize vector store
    store = VectorStore()

    if args.clear:
        print("Clearing existing index...")
        store.clear()

    all_documents: list[Document] = []

    # Ingest documentation
    if args.docs:
        docs_path = Path(args.docs)
        if not docs_path.exists():
            print(f"Error: Documentation path does not exist: {docs_path}")
            return 1

        print(f"Ingesting documentation from {docs_path}...")
        docs = ingest_docs(docs_path)
        print(f"  Found {len(docs)} documents")
        all_documents.extend(docs)

    # Ingest GitHub repository
    if args.repo:
        print(f"Ingesting repository {args.repo}...")
        clone_dir = Path("storage/repos")
        clone_dir.mkdir(parents=True, exist_ok=True)

        from app.ingestion.github import GitHubIngester
        ingester = GitHubIngester(args.repo, clone_dir=clone_dir)
        repo_docs = ingester.ingest()
        print(f"  Found {len(repo_docs)} files")
        all_documents.extend(repo_docs)

    if not all_documents:
        print("No documents found to ingest")
        return 1

    # Chunk documents
    print(f"Chunking {len(all_documents)} documents...")
    chunks = chunk_documents(all_documents)
    print(f"  Created {len(chunks)} chunks")

    # Generate embeddings
    print("Generating embeddings...")
    embeddings = embed_chunks(chunks)
    print(f"  Generated {len(embeddings)} embeddings")

    # Store in vector database
    print("Storing in vector database...")
    added = store.add_chunks(chunks, embeddings)
    print(f"  Stored {added} chunks")

    # Print stats
    stats = store.get_stats()
    print(f"\nIndex statistics:")
    print(f"  Total chunks: {stats['total_chunks']}")
    print(f"  Collection: {stats['collection_name']}")
    print(f"  Path: {stats['persist_path']}")

    print("\nIngestion complete!")
    return 0


if __name__ == "__main__":
    exit(main())
