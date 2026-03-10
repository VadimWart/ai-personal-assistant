"""
Chat Router — POST /api/chat, POST /api/switch-role
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from db import get_db, get_or_create_user, upsert_role_history, RoleHistory
from services.context_builder import build_context, load_system_prompt, format_history_entry
from services.gemini import generate_response
from services.rag import query_chunks
from services.memory import get_or_create_dev_user

router = APIRouter(prefix="/api", tags=["chat"])

VALID_ROLES = {"main", "fitness", "security", "dev", "business"}


class ChatRequest(BaseModel):
    message: str
    role: str = "main"
    user_id: str = "dev-user"  # Phase 5: wird durch Clerk JWT ersetzt


class ChatResponse(BaseModel):
    answer: str
    role: str
    chunks_used: int


class SwitchRoleRequest(BaseModel):
    new_role: str
    reset_history: bool = False
    user_id: str = "dev-user"


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    if req.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {VALID_ROLES}")

    # Get or create user
    user = get_or_create_dev_user(db, req.user_id)

    # 1. Load system prompt (will be cached in Phase 2)
    system_prompt = load_system_prompt(req.role, user)

    # 2. Fetch RAG chunks
    rag_chunks = query_chunks(
        user_id=str(user.id),
        query=req.message,
        role=req.role,
        top_k=3,
    )

    # 3. Build context (memory + history + RAG)
    context = build_context(
        db=db,
        user=user,
        role=req.role,
        message=req.message,
        rag_chunks=rag_chunks,
    )

    # 4. Call Gemini
    answer = generate_response(
        system_prompt=system_prompt,
        context=context,
        message=req.message,
    )

    # 5. Update role history (sliding window)
    history_obj = db.query(RoleHistory).filter_by(user_id=user.id, role=req.role).first()

    current_messages: list = []
    if history_obj and history_obj.messages:
        current_messages = list(history_obj.messages)

    current_messages.append(format_history_entry("user", req.message))
    current_messages.append(format_history_entry("assistant", answer))

    upsert_role_history(db, user.id, req.role, current_messages, max_messages=10)

    return ChatResponse(
        answer=answer,
        role=req.role,
        chunks_used=len(rag_chunks),
    )


@router.post("/switch-role")
def switch_role(req: SwitchRoleRequest, db: Session = Depends(get_db)):
    if req.new_role not in VALID_ROLES:
        raise HTTPException(
            status_code=400, detail=f"Invalid role. Must be one of: {VALID_ROLES}"
        )

    user = get_or_create_dev_user(db, req.user_id)

    if req.reset_history:
        history_obj = db.query(RoleHistory).filter_by(
            user_id=user.id, role=req.new_role
        ).first()
        if history_obj:
            history_obj.messages = []
            db.commit()

    return {
        "status": "switched",
        "new_role": req.new_role,
        "history_reset": req.reset_history,
    }
