"""
Gemini AI client service.
Wraps google-genai SDK for chat completions and embeddings.
"""
from typing import Any

from google import genai
from google.genai import types
from config import settings

client = genai.Client(api_key=settings.gemini_api_key)

CHAT_MODEL = "gemini-2.5-flash"
EMBED_MODEL = "gemini-embedding-001"


def generate_response(system_prompt: str, context: str, message: str) -> str:
    """
    Generate a response from Gemini with a structured context.

    Args:
        system_prompt: The role-specific system instructions (will be cached).
        context: The assembled context string (memory, history, RAG chunks).
        message: The user's current message.

    Returns:
        The AI response text.
    """
    full_prompt = f"{context}\n\n<user_message>{message}</user_message>"

    response = client.models.generate_content(
        model=CHAT_MODEL,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
        ),
        contents=full_prompt,
    )
    return response.text or ""


def embed_text(text: str) -> list[float]:
    """
    Create an embedding vector for a given text using Gemini Embeddings.

    Args:
        text: The text to embed.

    Returns:
        List of floats representing the embedding vector.
    """
    result = client.models.embed_content(
        model=EMBED_MODEL,
        contents=text,
    )
    embeddings = result.embeddings
    if embeddings is None or not embeddings:
        return []
    return embeddings[0].values or []


def embed_batch(texts: list[str]) -> list[list[float]]:
    """
    Create embedding vectors for a list of texts.

    Args:
        texts: List of strings to embed.

    Returns:
        List of embedding vectors.
    """
    contents: Any = texts
    result = client.models.embed_content(
        model=EMBED_MODEL,
        contents=contents,
    )
    embeddings = result.embeddings
    if embeddings is None:
        return []
    return [e.values or [] for e in embeddings]
