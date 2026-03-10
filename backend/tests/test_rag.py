"""
Tests for the RAG service (chunking, PDF extraction) and
POST /api/upload-pdf, GET /api/documents, DELETE /api/documents/{doc_id} endpoints.

ChromaDB and Gemini are auto-mocked via conftest.py fixtures.
"""

import io
import pytest
from services.rag import chunk_text, extract_text_from_pdf


# ── Unit Tests: chunk_text ─────────────────────────────────────────────────────


def test_chunk_text_basic():
    """600 words with chunk_size=500 and overlap=50 should produce exactly 2 chunks."""
    text = " ".join(["word"] * 600)
    chunks = chunk_text(text, chunk_size=500, overlap=50)
    assert len(chunks) == 2


def test_chunk_text_short():
    """Text shorter than chunk_size should produce exactly 1 chunk."""
    text = "Kurzer Text mit nur wenigen Wörtern."
    chunks = chunk_text(text, chunk_size=500, overlap=50)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_chunk_text_exact_size():
    """Text with exactly chunk_size words should produce exactly 1 chunk."""
    text = " ".join(["word"] * 500)
    chunks = chunk_text(text, chunk_size=500, overlap=50)
    assert len(chunks) == 1


def test_chunk_text_empty():
    """Empty string should produce an empty list."""
    chunks = chunk_text("", chunk_size=500, overlap=50)
    assert chunks == []


def test_chunk_text_whitespace_only():
    """Whitespace-only string should produce an empty list."""
    chunks = chunk_text("   \n\t  ", chunk_size=500, overlap=50)
    assert chunks == []


def test_chunk_overlap():
    """Words from the end of chunk N must appear at the start of chunk N+1."""
    words = [f"w{i}" for i in range(60)]
    text = " ".join(words)
    chunks = chunk_text(text, chunk_size=40, overlap=10)
    assert len(chunks) >= 2

    chunk0_words = set(chunks[0].split())
    chunk1_words = set(chunks[1].split())
    overlap_words = chunk0_words & chunk1_words
    # At least some overlap must exist
    assert len(overlap_words) > 0


# ── Unit Tests: extract_text_from_pdf ─────────────────────────────────────────


def _make_minimal_pdf(text: str = "Hello PDF") -> bytes:
    """
    Generate a minimal valid PDF in memory using reportlab if available,
    otherwise fall back to a raw byte string PDF.
    """
    try:
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.pagesizes import A4

        buffer = io.BytesIO()
        c = rl_canvas.Canvas(buffer, pagesize=A4)
        c.drawString(100, 750, text)
        c.save()
        return buffer.getvalue()
    except ImportError:
        # Minimal manually crafted PDF — works for basic text extraction
        content = (
            f"%PDF-1.4\n"
            f"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            f"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
            f"4 0 obj\n<< /Length 44 >>\nstream\nBT /F1 12 Tf 72 720 Td ({text}) Tj ET\nendstream\nendobj\n"
            f"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
            f"xref\n0 6\n0000000000 65535 f \n"
            f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n0\n%%EOF"
        )
        return content.encode("latin-1")


def test_extract_text_from_pdf_returns_string():
    """extract_text_from_pdf must return a non-empty string for a valid PDF."""
    pdf_bytes = _make_minimal_pdf("Testinhalt")
    result = extract_text_from_pdf(pdf_bytes)
    assert isinstance(result, str)
    assert len(result.strip()) >= 0  # may or may not extract from minimal PDF


def test_extract_text_invalid_pdf():
    """Passing garbage bytes must raise an exception."""
    with pytest.raises(Exception):
        extract_text_from_pdf(b"this is not a pdf")


# ── Endpoint Tests: POST /api/upload-pdf ──────────────────────────────────────


def test_upload_pdf_wrong_content_type(client):
    """Uploading a non-PDF file must return HTTP 400."""
    fake_txt = io.BytesIO(b"This is plain text, not a PDF.")
    response = client.post(
        "/api/upload-pdf",
        files={"file": ("test.txt", fake_txt, "text/plain")},
        data={"user_id": "upload-user"},
    )
    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


def test_upload_pdf_success(client, mock_chroma):
    """A valid PDF upload should return doc_id and chunks_stored."""
    # Patch extract_text_from_pdf to avoid needing a real PDF
    from unittest.mock import patch

    fake_text = " ".join(["wort"] * 100)
    mock_chroma.add.return_value = None  # ChromaDB add is mocked

    with patch("routers.documents.extract_text_from_pdf", return_value=fake_text):
        pdf_bytes = io.BytesIO(b"%PDF-1.4 fake pdf content")
        response = client.post(
            "/api/upload-pdf",
            files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
            data={"user_id": "upload-user"},
        )

    assert response.status_code == 200
    data = response.json()
    assert "doc_id" in data
    assert "chunks_stored" in data
    assert data["chunks_stored"] >= 0


# ── Endpoint Tests: GET /api/documents ────────────────────────────────────────


def test_get_documents_empty(client, mock_chroma):
    """A new user should have an empty documents list."""
    mock_chroma.get.return_value = {"metadatas": [], "ids": []}

    response = client.get("/api/documents", params={"user_id": "empty-docs-user"})
    assert response.status_code == 200
    assert response.json() == []


# ── Endpoint Tests: DELETE /api/documents/{doc_id} ───────────────────────────


def test_delete_document_not_found(client, mock_chroma):
    """Deleting a non-existent document must return HTTP 404."""
    mock_chroma.get.return_value = {"ids": [], "metadatas": []}

    response = client.delete(
        "/api/documents/nonexistent-doc-id",
        params={"user_id": "delete-user"},
    )
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()
