"""
Memory Service — Core Memory CRUD and role summary management.
"""
import uuid
from sqlalchemy.orm import Session
from db import User, get_or_create_user, upsert_role_summary, get_role_summary


def get_or_create_dev_user(db: Session, user_id_str: str = "dev-user") -> User:
    """
    Get or create a development user (no auth, for Phase 0/1 testing).
    Will be replaced by Clerk Auth in Phase 5.
    """
    return get_or_create_user(db, clerk_id=user_id_str, name="Dev User")


def get_core_memory(db: Session, user: User) -> str:
    """Return the user's core memory text."""
    return user.core_memory or ""


def update_core_memory(db: Session, user: User, new_memory: str) -> User:
    """Replace the user's core memory with new content."""
    user.core_memory = new_memory
    db.commit()
    db.refresh(user)
    return user


def update_profile(db: Session, user: User, profile_data: dict) -> User:
    """Merge new profile data into the user's profile_json."""
    current = user.profile_json or {}
    current.update(profile_data)
    user.profile_json = current
    db.commit()
    db.refresh(user)
    return user


def generate_core_memory_from_profile(profile: dict) -> str:
    """
    Generate a compact core memory text from onboarding profile data.
    This is a template — in Phase 2 Gemini will compress it automatically.
    """
    lines = [f"# Core Memory — {profile.get('name', 'User')}"]

    if beruf := profile.get("beruf"):
        lines.append(f"Beruf: {beruf}")
    if ziele := profile.get("ziele"):
        lines.append(f"Ziele: {', '.join(ziele) if isinstance(ziele, list) else ziele}")
    if training := profile.get("training"):
        lines.append(f"Training: {training}")
    if stil := profile.get("kommunikationsstil"):
        lines.append(f"Stil: {stil}")
    if familie := profile.get("familie"):
        lines.append(f"Familie: {familie}")
    if projekte := profile.get("projekte"):
        lines.append(f"Projekte: {', '.join(projekte) if isinstance(projekte, list) else projekte}")

    return "\n".join(lines)


def get_summary_for_role(db: Session, user: User, role: str) -> str:
    """Get the compressed summary for a specific role."""
    summary = get_role_summary(db, user.id, role)
    return summary.summary if summary else ""


def save_summary_for_role(db: Session, user: User, role: str, summary: str) -> None:
    """Save/update the compressed summary for a specific role."""
    upsert_role_summary(db, user.id, role, summary)
