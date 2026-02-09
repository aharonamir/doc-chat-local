"""Query engine module.

Implements RAG query engine per specs/07_query_engine.md.
"""

from dataclasses import dataclass
from openai import OpenAI

from app.config import config
from app.indexing import VectorStore, embed_query
from app.query.memory import SessionMemory


SYSTEM_PROMPT = """You are a helpful assistant that answers questions based on the provided documentation and code.

IMPORTANT RULES:
1. Only use information from the provided context to answer questions
2. If the answer cannot be found in the context, say "I couldn't find information about that in the documentation."
3. Always cite your sources using the format: [file_path | section_or_function]
4. Be concise and direct in your answers

Context will be provided in the following format:
---
Source: [file_path]
Section/Function: [section or function name]
Content: [relevant content]
---"""


@dataclass
class QueryResult:
    """Result of a query."""

    answer: str
    sources: list[str]


class QueryEngine:
    """RAG query engine with conversation memory."""

    def __init__(
        self,
        vector_store: VectorStore | None = None,
        memory: SessionMemory | None = None,
        llm_model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        """Initialize the query engine.

        Args:
            vector_store: Vector store instance. Creates default if None.
            memory: Session memory instance. Creates default if None.
            llm_model: LLM model to use. Defaults to config value.
            api_key: API key for LLM. Defaults to config value.
            base_url: Base URL for LLM API (for deepseek compatibility).
        """
        self.vector_store = vector_store or VectorStore()
        self.memory = memory or SessionMemory()
        self.llm_model = llm_model or config.LLM_MODEL
        self.api_key = api_key or config.OPENAI_API_KEY

        # Configure client based on model
        if "deepseek" in self.llm_model.lower():
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=base_url or "https://api.deepseek.com",
            )
        else:
            self.client = OpenAI(api_key=self.api_key, base_url=base_url)

    def query(
        self,
        question: str,
        session_id: str,
        top_k: int = config.TOP_K,
    ) -> QueryResult:
        """Execute a query with RAG.

        Args:
            question: User's question.
            session_id: Session identifier for memory.
            top_k: Number of chunks to retrieve.

        Returns:
            QueryResult with answer and sources.
        """
        # Get query embedding
        query_embedding = embed_query(question)

        # Retrieve relevant chunks
        results = self.vector_store.query(query_embedding, top_k=top_k)

        # Build context from retrieved chunks
        context = self._build_context(results)
        sources = self._extract_sources(results)

        # Get conversation history
        history = self.memory.get_history(session_id)

        # Build messages for LLM
        messages = self._build_messages(history, context, question)

        # Generate response
        response = self._generate_response(messages)

        # Update memory
        self.memory.add_message(session_id, "user", question)
        self.memory.add_message(session_id, "assistant", response)

        return QueryResult(answer=response, sources=sources)

    def _build_context(self, results: list[dict]) -> str:
        """Build context string from retrieved chunks.

        Args:
            results: List of retrieved chunk results.

        Returns:
            Formatted context string.
        """
        if not results:
            return "No relevant context found."

        context_parts = []
        for result in results:
            metadata = result["metadata"]
            file_path = metadata.get("file_path", "unknown")
            section = metadata.get("section") or metadata.get("code_block") or "N/A"
            content = result["content"]

            context_parts.append(
                f"---\nSource: [{file_path}]\nSection/Function: [{section}]\nContent: {content}\n---"
            )

        return "\n\n".join(context_parts)

    def _extract_sources(self, results: list[dict]) -> list[str]:
        """Extract source citations from results.

        Per specs/07_query_engine.md: [file_path | function_or_section]

        Args:
            results: List of retrieved chunk results.

        Returns:
            List of source citation strings.
        """
        sources = []
        seen = set()

        for result in results:
            metadata = result["metadata"]
            file_path = metadata.get("file_path", "unknown")
            section = metadata.get("section") or metadata.get("code_block") or ""

            if section:
                citation = f"[{file_path} | {section}]"
            else:
                citation = f"[{file_path}]"

            if citation not in seen:
                sources.append(citation)
                seen.add(citation)

        return sources

    def _build_messages(
        self,
        history: list[dict],
        context: str,
        question: str,
    ) -> list[dict]:
        """Build message list for LLM.

        Args:
            history: Conversation history.
            context: Retrieved context.
            question: Current question.

        Returns:
            List of message dicts for LLM API.
        """
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Add conversation history
        messages.extend(history)

        # Add current question with context
        user_message = f"""Based on the following context, please answer my question.

CONTEXT:
{context}

QUESTION: {question}"""

        messages.append({"role": "user", "content": user_message})

        return messages

    def _generate_response(self, messages: list[dict]) -> str:
        """Generate response using LLM.

        Args:
            messages: List of message dicts.

        Returns:
            Generated response string.
        """
        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )

        return response.choices[0].message.content or ""
