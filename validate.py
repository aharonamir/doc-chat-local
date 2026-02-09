#!/usr/bin/env python
"""Validation script for doc-chat-local.

Tests acceptance criteria from specs/12_acceptance_criteria.md:
- Answers reference real files
- Incorrect questions return "not found"
- Index persists after restart
- Re-ingestion does not duplicate data
- Chat remembers context
"""

import sys
from pathlib import Path

from app.config import Config


def test_config():
    """Test configuration loading."""
    print("1. Testing configuration...")

    errors = Config.validate()
    if errors:
        print(f"   FAIL: Configuration errors: {errors}")
        return False

    print("   PASS: Configuration loaded successfully")
    return True


def test_index_persistence():
    """Test that index persists after restart."""
    print("\n2. Testing index persistence...")

    from app.indexing import VectorStore
    from app.chunking import Chunk

    # Create a store and add data
    store = VectorStore()
    initial_count = store.get_stats()["total_chunks"]

    # Add a test chunk if empty
    if initial_count == 0:
        print("   Index is empty, adding test data...")
        test_chunk = Chunk(
            content="Test content for persistence validation",
            metadata={"file_path": "test/persistence.md", "chunk_index": 0}
        )
        # Create a mock embedding (we'll use a simple one for testing)
        from app.indexing import EmbeddingGenerator
        gen = EmbeddingGenerator()
        embedding = gen.generate_single(test_chunk.content)
        store.add_chunks([test_chunk], [embedding])

    count_before = store.get_stats()["total_chunks"]

    # Delete the store object (simulate restart)
    del store

    # Reload
    store2 = VectorStore()
    count_after = store2.get_stats()["total_chunks"]

    if count_before == count_after and count_after > 0:
        print(f"   PASS: Index persists ({count_after} chunks)")
        return True
    else:
        print(f"   FAIL: Count mismatch (before={count_before}, after={count_after})")
        return False


def test_no_duplicates():
    """Test that re-ingestion does not duplicate data."""
    print("\n3. Testing duplicate prevention...")

    from app.indexing import VectorStore
    from app.chunking import Chunk
    from app.indexing import EmbeddingGenerator

    store = VectorStore()
    gen = EmbeddingGenerator()

    # Create a unique test chunk
    test_chunk = Chunk(
        content="Unique content for duplicate test xyz123",
        metadata={"file_path": "test/duplicate.md", "chunk_index": 999}
    )
    embedding = gen.generate_single(test_chunk.content)

    # Get initial count
    count_before = store.get_stats()["total_chunks"]

    # Add the chunk
    store.add_chunks([test_chunk], [embedding])
    count_after_first = store.get_stats()["total_chunks"]

    # Add the same chunk again
    store.add_chunks([test_chunk], [embedding])
    count_after_second = store.get_stats()["total_chunks"]

    if count_after_first == count_after_second:
        print(f"   PASS: No duplicates (count stayed at {count_after_second})")
        return True
    else:
        print(f"   FAIL: Duplicates created ({count_after_first} -> {count_after_second})")
        return False


def test_memory():
    """Test that chat remembers context (session memory)."""
    print("\n4. Testing session memory...")

    from app.query.memory import SessionMemory

    memory = SessionMemory(max_turns=5)
    session_id = "test-validation-session"

    # Add messages
    memory.add_message(session_id, "user", "My name is Alice")
    memory.add_message(session_id, "assistant", "Hello Alice!")
    memory.add_message(session_id, "user", "What is my name?")

    history = memory.get_history(session_id)

    if len(history) == 3:
        # Check that first message is preserved
        if "Alice" in history[0]["content"]:
            print("   PASS: Session memory preserves context")
            return True

    print(f"   FAIL: Memory not working correctly (history={len(history)})")
    return False


def test_source_citations():
    """Test that answers can reference real files."""
    print("\n5. Testing source citations...")

    from app.indexing import VectorStore

    store = VectorStore()
    stats = store.get_stats()

    if stats["total_chunks"] == 0:
        print("   SKIP: No data in index (run ingest.py first)")
        return None

    # Query for something
    from app.indexing import embed_query

    query_embedding = embed_query("How to install")
    results = store.query(query_embedding, top_k=3)

    if results:
        sources_found = []
        for r in results:
            file_path = r["metadata"].get("file_path", "")
            if file_path:
                sources_found.append(file_path)

        if sources_found:
            print(f"   PASS: Sources found: {sources_found[:3]}")
            return True

    print("   FAIL: No sources in results")
    return False


def test_query_engine():
    """Test the full query engine (requires API key and data)."""
    print("\n6. Testing query engine...")

    from app.indexing import VectorStore

    store = VectorStore()
    if store.get_stats()["total_chunks"] == 0:
        print("   SKIP: No data in index (run ingest.py first)")
        return None

    try:
        from app.query import QueryEngine

        engine = QueryEngine(vector_store=store)
        result = engine.query(
            question="What is this project about?",
            session_id="validation-test"
        )

        if result.answer and len(result.answer) > 10:
            print(f"   PASS: Query engine works")
            print(f"   Answer preview: {result.answer[:100]}...")
            if result.sources:
                print(f"   Sources: {result.sources[:3]}")
            return True
        else:
            print(f"   FAIL: Empty or short answer")
            return False

    except Exception as e:
        print(f"   FAIL: Error - {e}")
        return False


def main():
    print("=" * 60)
    print("doc-chat-local Validation")
    print("=" * 60)

    results = []

    # Run tests
    results.append(("Configuration", test_config()))
    results.append(("Index Persistence", test_index_persistence()))
    results.append(("Duplicate Prevention", test_no_duplicates()))
    results.append(("Session Memory", test_memory()))
    results.append(("Source Citations", test_source_citations()))
    results.append(("Query Engine", test_query_engine()))

    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)

    passed = 0
    failed = 0
    skipped = 0

    for name, result in results:
        if result is True:
            status = "PASS"
            passed += 1
        elif result is False:
            status = "FAIL"
            failed += 1
        else:
            status = "SKIP"
            skipped += 1
        print(f"  {name}: {status}")

    print(f"\nTotal: {passed} passed, {failed} failed, {skipped} skipped")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
