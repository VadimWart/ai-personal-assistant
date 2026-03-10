"""
Documents Router — POST /api/upload-pdf, GET /api/documents, DELETE /api/documents/{doc_id}
"""
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session
from db import get_db
from services.rag import extract_text_from_pdf, ingest_document, list_documents, delete_document
from services.memory import get_or_create_dev_user

router = APIRouter(prefix="/api", tags=["documents"])

ALLOWED_MIME_TYPES = {"application/pdf"}
MAX_FILE_SIZE_MB = 20


class DocumentMeta(BaseModel):
    doc_id: str
    filename: str
    role_scope: str


@router.post("/upload-pdf", response_model=dict)
async def upload_pdf(
    file: UploadFile = File(...),
    role_scope: str = Form(default="all"),
    user_id: str = Form(default="dev-user"),
    db: Session = Depends(get_db),
):
    """
    Upload a PDF, extract text, chunk it, embed it and store in ChromaDB.

    - role_scope: 'all' (visible to all roles) or specific role name like 'fitness'
    - user_id: temporary dev placeholder, will be Clerk JWT in Phase 5
    """
    # Validate mime type
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Only PDF files are supported. Got: {file.content_type}",
        )

    pdf_bytes = await file.read()

    # Validate file size
    size_mb = len(pdf_bytes) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Maximum is {MAX_FILE_SIZE_MB} MB.",
        )

    user = get_or_create_dev_user(db, user_id)

    # Extract text
    try:
        text = extract_text_from_pdf(pdf_bytes)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to extract text from PDF: {e}")

    if not text.strip():
        raise HTTPException(status_code=422, detail="PDF appears to be empty or image-only.")

    # Ingest into ChromaDB
    doc_id = str(uuid.uuid4())
    chunks_stored = ingest_document(
        user_id=str(user.id),
        doc_id=doc_id,
        filename=file.filename or "unknown.pdf",
        text=text,
        role_scope=role_scope,
    )

    return {
        "doc_id": doc_id,
        "filename": file.filename,
        "chunks_stored": chunks_stored,
        "role_scope": role_scope,
        "size_mb": round(size_mb, 2),
    }


@router.get("/documents", response_model=list[DocumentMeta])
def get_documents(user_id: str = "dev-user", db: Session = Depends(get_db)):
    """List all uploaded documents for the current user."""
    user = get_or_create_dev_user(db, user_id)
    docs = list_documents(str(user.id))
    return [DocumentMeta(**d) for d in docs]


@router.delete("/documents/{doc_id}")
def delete_doc(doc_id: str, user_id: str = "dev-user", db: Session = Depends(get_db)):
    """Delete all chunks of a specific document."""
    user = get_or_create_dev_user(db, user_id)
    deleted = delete_document(str(user.id), doc_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted_chunks": deleted, "doc_id": doc_id}
