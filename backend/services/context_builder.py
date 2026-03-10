"""
Context Builder Service.
Assembles the structured prompt context from all memory layers.
"""
import uuid
from pathlib import Path
from typing import Optional
from sqlalchemy.orm import Session
from db import get_role_history, get_role_summary, User

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

# Token budget targets (approximate)
# System Prompt: ~800t (cached)
# Core Memory:   ~200t
# Role Summary:  ~150t
# RAG Chunks:    ~400t
# Chat History:  ~300t
# User Message:  ~50t
# TOTAL:         ~1,900t


def load_system_prompt(role: str, user: Optional[User] = None) -> str:
    """Load the system prompt markdown for a given role and inject user data."""
    prompt_file = PROMPTS_DIR / f"{role}.md"
    if prompt_file.exists():
        prompt = prompt_file.read_text(encoding="utf-8")
        if user:
            name = user.name if user.name else "dem Nutzer"
            prompt = prompt.replace('{{ user_name | default("dem Nutzer") }}', name)
            prompt = prompt.replace('{{ user_name }}', name)
        return prompt
    # Fallback
    return f"You are a helpful AI assistant acting as a {role}."


def build_context(
    db: Session,
    user: User,
    role: str,
    message: str,
    rag_chunks: Optional[list[str]] = None,
) -> str:
    """
    Build the full structured context string for a Gemini request.

    Layers (in order, from cached to dynamic):
      1. Core Memory  — who the user is (always included, all roles)
      2. Role Summary — compressed older session knowledge for this role
      3. RAG Chunks   — top-3 document chunks from ChromaDB (query-specific)
      4. Role History — last 5 messages for this role (sliding window)

    Args:
        db: SQLAlchemy DB session.
        user: The current User ORM object.
        role: Active role key (e.g. 'fitness', 'security', 'main').
        message: The incoming user message (used for RAG query externally).
        rag_chunks: Pre-fetched RAG chunks (list of strings) or None.

    Returns:
        XML-tagged context string ready to be injected before the user message.
    """
    # Core Memory
    core_memory = user.core_memory or ""

    # Role-specific summary
    summary_obj = get_role_summary(db, user.id, role)
    role_summary = summary_obj.summary if summary_obj else ""

    # Role-specific chat history (last 5 messages)
    history_obj = get_role_history(db, user.id, role)
    recent_messages = ""
    if history_obj and history_obj.messages:
        last_5 = history_obj.messages[-10:]  # last 10 items = 5 turns
        for msg in last_5:
            r = msg.get("role", "user")
            c = msg.get("content", "")
            recent_messages += f"<message role='{r}'>{c}</message>\n"

    # RAG Chunks (injected from router after ChromaDB query)
    rag_content = "\n\n".join(rag_chunks) if rag_chunks else ""

    context = f"""<core_memory>
{core_memory}
</core_memory>

<session_summary>
{role_summary}
</session_summary>

<documents>
{rag_content}
</documents>

<recent_history>
{recent_messages.strip()}
</recent_history>"""

    return context.strip()


def format_history_entry(role: str, content: str) -> dict:
    """Create a history message dict compatible with JSONB storage."""
    from datetime import datetime

    return {
        "role": role,
        "content": content,
        "timestamp": datetime.utcnow().isoformat(),
    }
