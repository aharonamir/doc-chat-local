"""Streamlit Chat UI.

Implements chat interface per specs/09_ui.md.
"""

import uuid
import streamlit as st
import requests

# API endpoint (configurable via environment or default)
API_URL = "http://localhost:8000"


def init_session_state():
    """Initialize session state variables."""
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())

    if "messages" not in st.session_state:
        st.session_state.messages = []


def new_session():
    """Start a new session with empty memory."""
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.messages = []


def query_api(question: str, session_id: str) -> dict:
    """Send query to the API.

    Args:
        question: User's question.
        session_id: Session identifier.

    Returns:
        Response dict with answer and sources.
    """
    try:
        response = requests.post(
            f"{API_URL}/query",
            json={"question": question, "session_id": session_id},
            timeout=60,
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError:
        return {
            "answer": "Could not connect to the API. Please ensure the server is running.",
            "sources": [],
        }
    except requests.exceptions.Timeout:
        return {
            "answer": "Request timed out. Please try again.",
            "sources": [],
        }
    except Exception as e:
        return {
            "answer": f"Error: {str(e)}",
            "sources": [],
        }


def display_sources(sources: list[str]):
    """Display sources in an expandable section.

    Per specs/09_ui.md: Sources always visible, expandable list.

    Args:
        sources: List of source citations.
    """
    if sources:
        with st.expander("Sources", expanded=True):
            for source in sources:
                st.markdown(f"- `{source}`")


def main():
    """Main Streamlit application."""
    st.set_page_config(
        page_title="doc-chat-local",
        page_icon="📚",
        layout="centered",
    )

    st.title("📚 doc-chat-local")
    st.caption("Local-first knowledge assistant")

    # Initialize session
    init_session_state()

    # Sidebar
    with st.sidebar:
        st.header("Session")
        st.text(f"ID: {st.session_state.session_id[:8]}...")

        if st.button("New Session"):
            new_session()
            st.rerun()

        st.divider()
        st.markdown("**About**")
        st.markdown(
            "Ask questions about your documentation and code repositories."
        )

    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            # Show sources for assistant messages
            if message["role"] == "assistant" and message.get("sources"):
                display_sources(message["sources"])

    # Chat input
    if prompt := st.chat_input("Ask a question..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        # Get response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response = query_api(prompt, st.session_state.session_id)

            st.markdown(response["answer"])
            display_sources(response.get("sources", []))

        # Add assistant message to history
        st.session_state.messages.append({
            "role": "assistant",
            "content": response["answer"],
            "sources": response.get("sources", []),
        })


if __name__ == "__main__":
    main()
