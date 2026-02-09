"""FastAPI application.

Implements API endpoints per specs/08_api.md.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.config import config
from app.indexing import VectorStore
from app.query import QueryEngine, SessionMemory


class QueryRequest(BaseModel):
    """Request schema for /query endpoint."""

    question: str = Field(..., min_length=1, description="The question to ask")
    session_id: str = Field(..., min_length=1, description="Session identifier")


class QueryResponse(BaseModel):
    """Response schema for /query endpoint."""

    answer: str = Field(..., description="The generated answer")
    sources: list[str] = Field(default_factory=list, description="Source citations")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        Configured FastAPI instance.
    """
    application = FastAPI(
        title="doc-chat-local",
        description="Local-first knowledge assistant using RAG",
        version="1.0.0",
    )

    # Initialize shared components
    vector_store = VectorStore()
    memory = SessionMemory()
    query_engine = QueryEngine(vector_store=vector_store, memory=memory)

    # Store in app state for access in routes
    application.state.query_engine = query_engine
    application.state.vector_store = vector_store

    @application.post("/query", response_model=QueryResponse)
    async def query(request: QueryRequest) -> QueryResponse:
        """Execute a query against the knowledge base.

        Args:
            request: Query request with question and session_id.

        Returns:
            QueryResponse with answer and sources.

        Raises:
            HTTPException: 400 for invalid input, 500 for internal errors.
        """
        # Validate input (Pydantic handles basic validation)
        if not request.question.strip():
            raise HTTPException(status_code=400, detail="Question cannot be empty")

        if not request.session_id.strip():
            raise HTTPException(status_code=400, detail="Session ID cannot be empty")

        try:
            result = application.state.query_engine.query(
                question=request.question,
                session_id=request.session_id,
            )

            return QueryResponse(
                answer=result.answer,
                sources=result.sources,
            )

        except Exception as e:
            # Log the error (in production, use proper logging)
            print(f"Error processing query: {e}")
            raise HTTPException(status_code=500, detail="Internal server error")

    @application.get("/health")
    async def health():
        """Health check endpoint."""
        return {"status": "healthy"}

    @application.get("/stats")
    async def stats():
        """Get index statistics."""
        return application.state.vector_store.get_stats()

    return application


# Default app instance
app = create_app()
