"""
Memory Router — GET /api/memory, PATCH /api/memory, POST /api/onboarding
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from db import get_db
from services.memory import (
    get_or_create_dev_user,
    get_core_memory,
    update_core_memory,
    update_profile,
    generate_core_memory_from_profile,
    get_summary_for_role,
    save_summary_for_role,
)

router = APIRouter(prefix="/api", tags=["memory"])


class MemoryUpdateRequest(BaseModel):
    core_memory: str
    user_id: str = "dev-user"


class OnboardingRequest(BaseModel):
    user_id: str = "dev-user"
    name: str
    beruf: str = ""
    ziele: list[str] = []
    training: str = ""
    kommunikationsstil: str = "direkt und praktisch"
    familie: str = ""
    projekte: list[str] = []
    extra: dict = {}


@router.get("/memory")
def get_memory(user_id: str = "dev-user", db: Session = Depends(get_db)):
    """Retrieve the current user's core memory and profile."""
    user = get_or_create_dev_user(db, user_id)
    return {
        "core_memory": get_core_memory(db, user),
        "profile": user.profile_json,
        "user_id": str(user.id),
        "name": user.name,
    }


@router.patch("/memory")
def patch_memory(req: MemoryUpdateRequest, db: Session = Depends(get_db)):
    """Manually update the user's core memory text."""
    user = get_or_create_dev_user(db, req.user_id)
    updated_user = update_core_memory(db, user, req.core_memory)
    return {"core_memory": updated_user.core_memory, "status": "updated"}


@router.post("/onboarding")
def onboarding(req: OnboardingRequest, db: Session = Depends(get_db)):
    """
    Initial user onboarding — saves profile and generates core memory.
    This is the starting point: no AI compression yet (Phase 2 will add it).
    """
    user = get_or_create_dev_user(db, req.user_id)
    user.name = req.name

    profile_data = {
        "beruf": req.beruf,
        "ziele": req.ziele,
        "training": req.training,
        "kommunikationsstil": req.kommunikationsstil,
        "familie": req.familie,
        "projekte": req.projekte,
        **req.extra,
    }
    update_profile(db, user, profile_data)

    # Generate compact core_memory from profile
    core_memory = generate_core_memory_from_profile({"name": req.name, **profile_data})
    updated_user = update_core_memory(db, user, core_memory)

    return {
        "status": "onboarding_complete",
        "core_memory": updated_user.core_memory,
        "profile": updated_user.profile_json,
    }


class SummaryUpdateRequest(BaseModel):
    user_id: str = "dev-user"
    role: str
    summary: str


@router.get("/memory/summary/{role}")
def get_summary(role: str, user_id: str = "dev-user", db: Session = Depends(get_db)):
    """Get the role-specific compressed summary."""
    user = get_or_create_dev_user(db, user_id)
    summary = get_summary_for_role(db, user, role)
    return {"role": role, "summary": summary}


@router.patch("/memory/summary")
def update_summary(req: SummaryUpdateRequest, db: Session = Depends(get_db)):
    """Manually update a role-specific summary."""
    user = get_or_create_dev_user(db, req.user_id)
    save_summary_for_role(db, user, req.role, req.summary)
    return {"status": "updated", "role": req.role}
