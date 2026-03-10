"""
RAG Service — PDF ingestion and semantic search via ChromaDB.
"""
import uuid
from pathlib import Path
from typing import Any, Optional, cast

import chromadb
import chromadb.api
from chromadb.config import Settings as ChromaSettings
from services.gemini import embed_text, embed_batch
from config import settings

# ── ChromaDB Client (lazy — connects only when first used) ────────────────────

_chroma_client: Optional[chromadb.api.ClientAPI] = None

COLLECTION_NAME = "ai_assistant_docs"


def get_chroma_client() -> chromadb.api.ClientAPI:
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _chroma_client



def get_collection() -> chromadb.Collection:
    """Get or create the ChromaDB collection."""
    return get_chroma_client().get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


# ── Text Chunking ─────────────────────────────────────────────────────────────


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """
    Split text into overlapping chunks by word count (approximate tokens).

    Args:
        text: The raw text to chunk.
        chunk_size: Target words per chunk (≈ tokens).
        overlap: Number of words to overlap between chunks.

    Returns:
        List of text chunks.
    """
    words = text.split()
    chunks: list[str] = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        
        # If we already reached the end, don't advance start endlessly
        if end >= len(words):
            break
            
        start += chunk_size - overlap

    return chunks


# ── PDF Extraction ────────────────────────────────────────────────────────────


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """
    Extract all text from a PDF file using PyMuPDF.

    Args:
        pdf_bytes: Raw bytes of the PDF file.

    Returns:
        Extracted text as a single string.
    """
    import fitz  # PyMuPDF

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text_parts: list[str] = [str(page.get_text()) for page in doc]
    doc.close()
    return "\n".join(text_parts)


# ── Ingestion Pipeline ────────────────────────────────────────────────────────


def ingest_document(
    user_id: str,
    doc_id: str,
    filename: str,
    text: str,
    role_scope: str = "all",
) -> int:
    """
    Chunk, embed and store document in ChromaDB.

    Args:
        user_id: The user's UUID (as string) for filtering.
        doc_id: Unique document identifier.
        filename: Original filename (stored in metadata).
        text: Extracted document text.
        role_scope: Which role can access this doc ('all' or role name).

    Returns:
        Number of chunks stored.
    """
    collection = get_collection()
    chunks = chunk_text(text)

    if not chunks:
        return 0

    embeddings = embed_batch(chunks)

    ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
    metadatas: list[dict[str, str | int]] = [
        {
            "user_id": user_id,
            "doc_id": doc_id,
            "filename": filename,
            "chunk_index": i,
            "role_scope": role_scope,
        }
        for i in range(len(chunks))
    ]

    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=cast(Any, embeddings),
        metadatas=cast(Any, metadatas),
    )

    return len(chunks)


# ── Query ─────────────────────────────────────────────────────────────────────


def query_chunks(
    user_id: str,
    query: str,
    role: str = "all",
    top_k: int = 3,
) -> list[str]:
    """
    Semantic search for relevant document chunks.

    Args:
        user_id: The user's UUID string for filtering.
        query: The user's message to embed and search.
        role: Active role — used to filter role-scoped documents.
        top_k: Number of top chunks to return.

    Returns:
        List of relevant text chunks.
    """
    collection = get_collection()
    query_embedding = embed_text(query)

    # Filter: user's own docs + matching role scope
    where_filter: dict[str, Any] = {
        "$and": [
            {"user_id": {"$eq": user_id}},
            {"$or": [{"role_scope": {"$eq": "all"}}, {"role_scope": {"$eq": role}}]},
        ]
    }

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=cast(Any, where_filter),
        include=["documents"],
    )

    raw_documents = results.get("documents")
    if raw_documents is None or not raw_documents:
        return []
    return [str(d) for d in raw_documents[0]]


# ── List Documents ────────────────────────────────────────────────────────────


def list_documents(user_id: str) -> list[dict[str, str]]:
    """
    List all document metadata for a user (deduplicated by doc_id).

    Args:
        user_id: The user's UUID string.

    Returns:
        List of document metadata dicts.
    """
    collection = get_collection()

    results = collection.get(
        where={"user_id": {"$eq": user_id}},
        include=["metadatas"],
    )

    raw_metadatas = results.get("metadatas")
    if raw_metadatas is None:
        return []

    # Deduplicate by doc_id
    seen: dict[str, dict[str, str]] = {}
    for meta in raw_metadatas:
        if meta is None:
            continue
        doc_id = str(meta.get("doc_id", ""))
        if doc_id and doc_id not in seen:
            seen[doc_id] = {
                "doc_id": doc_id,
                "filename": str(meta.get("filename", "unknown")),
                "role_scope": str(meta.get("role_scope", "all")),
            }

    return list(seen.values())


# ── Delete ────────────────────────────────────────────────────────────────────


def delete_document(user_id: str, doc_id: str) -> int:
    """
    Delete all chunks of a document for a user.

    Returns:
        Number of chunks deleted.
    """
    collection = get_collection()

    results = collection.get(
        where={"$and": [{"user_id": {"$eq": user_id}}, {"doc_id": {"$eq": doc_id}}]},
        include=["metadatas"],
    )

    ids_to_delete = results.get("ids", [])
    if ids_to_delete:
        collection.delete(ids=ids_to_delete)

    return len(ids_to_delete)
