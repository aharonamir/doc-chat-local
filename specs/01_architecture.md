## Architecture Overview

```
User
 ↓
Streamlit Chat UI
 ↓
FastAPI Backend
 ↓
Query Engine
 ↓
Vector Store (ChromaDB)
 ↑
Ingestion Pipeline (Docs + GitHub)
```

## Component Responsibilities

* **Streamlit UI**

  * Capture user queries
  * Display answers and sources

* **FastAPI**

  * Stateless query endpoint
  * Session routing

* **Query Engine**

  * Similarity search
  * Prompt assembly
  * Citation extraction

* **Vector Store**

  * Persistent embeddings
  * Metadata filtering

* **Ingestion**

  * Load content
  * Chunk intelligently
  * Attach metadata
