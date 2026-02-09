# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

doc-chat-local is a local-first RAG (Retrieval-Augmented Generation) knowledge assistant that answers questions about documentation and GitHub repositories. It uses LlamaIndex, ChromaDB, and a DeepSeek/OpenAI LLM with a FastAPI backend and Streamlit chat UI.

## Commands

```bash
# Install dependencies (Python 3.11+)
pip install -r requirements.txt

# Ingest documentation into the vector store
python ingest.py --docs ./data/docs
python ingest.py --repo https://github.com/owner/repo
python ingest.py --docs ./data/docs --repo https://github.com/owner/repo --clear

# Run the FastAPI backend (port 8000, auto-reload)
python run_api.py

# Run the Streamlit UI (port 8501, requires API running)
python run_ui.py

# Run validation tests (some tests require ingested data)
python validate.py
```

## Architecture

The system has two main pipelines:

**Ingestion pipeline** (`ingest.py` entry point):
`DocIngester/GitHubIngester` → `Chunker` → `EmbeddingGenerator` → `VectorStore (ChromaDB)`

**Query pipeline** (`run_api.py` + `run_ui.py` entry points):
`Streamlit UI` → `FastAPI /query` → `QueryEngine` (embed query → vector search → build context + history → LLM call → extract citations) → response with sources

### Module layout under `app/`

- **`config.py`** — Central configuration loaded from `.env` via python-dotenv. All settings (models, chunk sizes, paths, top-k) live here.
- **`ingestion/`** — `docs.py` loads local .md/.txt/.html files; `github.py` clones repos and reads code files. Both produce `Document` objects.
- **`chunking/chunker.py`** — Splits documents into chunks. Docs split by markdown headers (500 tokens). Code split by function/class extraction via regex (Python) or brace-matching (JS/TS), with 400-token sliding window fallback.
- **`indexing/embeddings.py`** — Wraps OpenAI embedding API with batch processing (100 per batch).
- **`indexing/vector_store.py`** — ChromaDB wrapper. Collection: `doc_chat_local`. Uses cosine similarity. Deduplication via upsert with chunk IDs (`file_path::chunk_index`). Metadata values must be str/int/float/bool (lists are joined to comma-separated strings).
- **`query/engine.py`** — Orchestrates the RAG pipeline. Builds LLM messages with system prompt, conversation history, retrieved context, and user question. Extracts `[file_path | section]` citations from LLM output.
- **`query/memory.py`** — In-memory per-session conversation history, auto-trimmed to 5 turns (10 messages).
- **`api/main.py`** — FastAPI app with `POST /query`, `GET /health`, `GET /stats`. Initializes VectorStore, SessionMemory, QueryEngine on startup via `app.state`.
- **`ui/main.py`** — Streamlit chat interface. Talks to the API at `http://localhost:8000`.

### Storage

- `storage/chroma/` — Persistent ChromaDB vector index
- `storage/repos/` — Temporarily cloned GitHub repos (during ingestion)
- `data/docs/` — Sample documentation for ingestion

## Key Configuration (`.env`)

- `OPENAI_API_KEY` — Required. Used for embeddings and LLM.
- `LLM_MODEL` — Default: `deepseek-chat`
- `EMBEDDING_MODEL` — Default: `text-embedding-3-large`
- `LLM_BASE_URL` — For non-OpenAI providers (e.g., `https://api.deepseek.com`)
- `CHROMA_PATH` — Default: `./storage/chroma`

## Implementation Notes

- The project uses DeepSeek as the default LLM with a custom `base_url` in the query engine, while embeddings go through OpenAI's API directly.
- Token estimation uses ~4 chars/token approximation (no tokenizer dependency).
- The `specs/` directory contains the original design specifications — refer to these for intended behavior when requirements are ambiguous.
- No formal test framework (pytest, etc.) is used; `validate.py` is the test harness with 6 sequential checks.
