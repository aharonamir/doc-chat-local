# doc-chat-local

A local-first knowledge assistant that answers questions about your documentation and GitHub repositories using Retrieval-Augmented Generation (RAG). Inspired by [kapa.ai](https://kapa.ai).

Ingest Markdown, TXT, HTML files or entire GitHub repos, then ask questions in a conversational chat UI — with source citations on every answer.

## Features

- **Documentation ingestion** — Markdown, TXT, and HTML files with header-aware chunking
- **GitHub repository ingestion** — Clone and index code + docs from any public repo
- **Vector search with citations** — Every answer includes `[file | section]` source references
- **Conversational memory** — Follow-up questions remember context (5-turn window)
- **Web chat UI** — Clean Streamlit interface with session management
- **REST API** — FastAPI backend with Swagger docs at `/docs`
- **Persistent index** — ChromaDB stores embeddings on disk; survives restarts
- **Duplicate prevention** — Re-ingesting the same content won't bloat the index

## Quick Start

### Prerequisites

- Python 3.11+
- An [OpenAI API key](https://platform.openai.com/api-keys) (for embeddings) and/or a [DeepSeek API key](https://platform.deepseek.com/) (for the LLM)

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and add your API keys:

```env
OPENAI_API_KEY=your_key_here
LLM_MODEL=deepseek-chat
EMBEDDING_MODEL=text-embedding-3-large
LLM_BASE_URL=https://api.deepseek.com    # omit for OpenAI
CHROMA_PATH=./storage/chroma
```

### 3. Ingest content

```bash
# Index local documentation
python ingest.py --docs ./data/docs

# Index a GitHub repository
python ingest.py --repo https://github.com/owner/repo

# Both at once, clearing the existing index first
python ingest.py --docs ./data/docs --repo https://github.com/owner/repo --clear
```

### 4. Start the application

Run both the API server and the UI (in separate terminals):

```bash
# Terminal 1 — API backend (port 8000)
python run_api.py

# Terminal 2 — Chat UI (port 8501)
python run_ui.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser and start asking questions.

## API Reference

The FastAPI backend exposes interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

| Endpoint | Method | Description |
|---|---|---|
| `/query` | POST | Ask a question. Body: `{ "question": "...", "session_id": "..." }` |
| `/health` | GET | Health check |
| `/stats` | GET | Index statistics (chunk count, etc.) |

**Example:**

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "How do I install this?", "session_id": "my-session"}'
```

**Response:**

```json
{
  "answer": "To install, run `pip install -r requirements.txt`.",
  "sources": ["getting-started.md | Installation"]
}
```

## Architecture

```
                ┌──────────────────┐
                │  Streamlit UI    │ :8501
                └────────┬─────────┘
                         │ HTTP
                ┌────────▼─────────┐
                │  FastAPI API     │ :8000
                └────────┬─────────┘
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
   ┌────────────┐ ┌───────────┐ ┌────────────┐
   │  Query     │ │  Session  │ │  Vector    │
   │  Engine    │ │  Memory   │ │  Store     │
   │  (RAG)     │ │           │ │  (Chroma)  │
   └──────┬─────┘ └───────────┘ └────────────┘
          │
    ┌─────┴──────┐
    ▼            ▼
 ┌───────┐  ┌────────┐
 │  LLM  │  │Embeddings│
 └───────┘  └────────┘
```

**Ingestion pipeline:** `DocIngester` / `GitHubIngester` → `Chunker` → `EmbeddingGenerator` → `VectorStore`

**Query pipeline:** Embed question → retrieve top-k chunks → build prompt with context + history → LLM generates answer → extract citations

## Project Structure

```
app/
├── config.py              # Configuration (env vars, defaults)
├── api/main.py            # FastAPI endpoints
├── ui/main.py             # Streamlit chat interface
├── ingestion/
│   ├── docs.py            # Local file ingestion (.md, .txt, .html)
│   └── github.py          # GitHub repo cloning & ingestion
├── chunking/chunker.py    # Header-aware doc + code-aware chunking
├── indexing/
│   ├── embeddings.py      # OpenAI embedding generation
│   └── vector_store.py    # ChromaDB storage & search
└── query/
    ├── engine.py           # RAG orchestration & LLM calls
    └── memory.py           # Per-session conversation history
```

| File | Purpose |
|---|---|
| `ingest.py` | CLI for ingesting docs and repos into the index |
| `run_api.py` | Starts the FastAPI server |
| `run_ui.py` | Starts the Streamlit UI |
| `validate.py` | Runs validation checks (config, persistence, memory, citations) |

## Validation

```bash
python validate.py
```

Runs 6 checks: config loading, index persistence, duplicate prevention, session memory, source citation extraction, and end-to-end query. Some checks require ingested data — run `ingest.py` first.

## License

This project is for personal and internal use.
