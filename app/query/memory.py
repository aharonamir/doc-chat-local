"""Session memory module.

Implements session-based conversation memory per specs/10_memory.md.
"""

from dataclasses import dataclass, field
from collections import defaultdict

from app.config import config


@dataclass
class Message:
    """A single message in conversation history."""

    role: str  # "user" or "assistant"
    content: str


class SessionMemory:
    """Manages session-based conversation memory.

    Per specs/10_memory.md:
    - Session-based, in-memory only
    - Last 5 user/assistant turns
    - Older messages discarded
    """

    def __init__(self, max_turns: int | None = None):
        """Initialize session memory.

        Args:
            max_turns: Maximum turns to keep. Defaults to config value.
        """
        self.max_turns = max_turns or config.MAX_MEMORY_TURNS
        self._sessions: dict[str, list[Message]] = defaultdict(list)

    def add_message(self, session_id: str, role: str, content: str) -> None:
        """Add a message to session history.

        Args:
            session_id: Session identifier.
            role: Message role ("user" or "assistant").
            content: Message content.
        """
        self._sessions[session_id].append(Message(role=role, content=content))
        self._trim_session(session_id)

    def get_history(self, session_id: str) -> list[dict]:
        """Get conversation history for a session.

        Args:
            session_id: Session identifier.

        Returns:
            List of message dicts with 'role' and 'content'.
        """
        messages = self._sessions.get(session_id, [])
        return [{"role": msg.role, "content": msg.content} for msg in messages]

    def clear_session(self, session_id: str) -> None:
        """Clear a session's history.

        Args:
            session_id: Session identifier.
        """
        if session_id in self._sessions:
            del self._sessions[session_id]

    def _trim_session(self, session_id: str) -> None:
        """Trim session to max_turns (pairs of user/assistant messages).

        Args:
            session_id: Session identifier.
        """
        messages = self._sessions[session_id]

        # Each turn is a user + assistant pair, so max messages = max_turns * 2
        max_messages = self.max_turns * 2

        if len(messages) > max_messages:
            # Keep only the most recent messages
            self._sessions[session_id] = messages[-max_messages:]
