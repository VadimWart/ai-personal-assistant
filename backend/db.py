import uuid
from datetime import datetime
from sqlalchemy import create_engine, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import (
    sessionmaker,
    DeclarativeBase,
    Mapped,
    mapped_column,
    Session,
    relationship,
)
from typing import Any, List
from config import settings


engine = create_engine(settings.database_url, echo=settings.environment == "development")
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    clerk_id: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(256), nullable=True)
    email: Mapped[str] = mapped_column(String(256), unique=True, index=True, nullable=True)
    profile_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    core_memory: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    histories: Mapped[list["RoleHistory"]] = relationship(
        "RoleHistory", back_populates="user", cascade="all, delete-orphan"
    )
    summaries: Mapped[list["RoleSummary"]] = relationship(
        "RoleSummary", back_populates="user", cascade="all, delete-orphan"
    )


class RoleHistory(Base):
    """Stores the last N messages per role per user."""

    __tablename__ = "role_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(64), index=True)  # 'main', 'fitness', 'security', etc.
    messages: Mapped[List[dict[str, Any]]] = mapped_column(JSONB, default=list)  # [{role, content, timestamp}]
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user: Mapped["User"] = relationship("User", back_populates="histories")


class RoleSummary(Base):
    """Stores compressed summary of older sessions per role per user."""

    __tablename__ = "role_summary"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(64), index=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user: Mapped["User"] = relationship("User", back_populates="summaries")


# Dependency Injection helper
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── CRUD helpers ─────────────────────────────────────────────────────────────


def get_or_create_user(db: Session, clerk_id: str, name: str = "", email: str = "") -> User:
    user = db.query(User).filter_by(clerk_id=clerk_id).first()
    if not user:
        user = User(clerk_id=clerk_id, name=name, email=email)  # type: ignore
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_role_history(db: Session, user_id: uuid.UUID, role: str) -> RoleHistory | None:
    return db.query(RoleHistory).filter_by(user_id=user_id, role=role).first()


def upsert_role_history(
    db: Session, user_id: uuid.UUID, role: str, messages: List[dict[str, Any]], max_messages: int = 10
) -> RoleHistory:
    """Keep the last max_messages entries (sliding window)."""
    history = get_role_history(db, user_id, role)
    if not history:
        history = RoleHistory(user_id=user_id, role=role, messages=messages[slice(-max_messages, None)])  # type: ignore
        db.add(history)
    else:
        history.messages = messages[slice(-max_messages, None)]
        history.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(history)
    return history


def get_role_summary(db: Session, user_id: uuid.UUID, role: str) -> RoleSummary | None:
    return db.query(RoleSummary).filter_by(user_id=user_id, role=role).first()


def upsert_role_summary(
    db: Session, user_id: uuid.UUID, role: str, summary: str
) -> RoleSummary:
    existing = get_role_summary(db, user_id, role)
    if not existing:
        existing = RoleSummary(user_id=user_id, role=role, summary=summary)  # type: ignore
        db.add(existing)
    else:
        existing.summary = summary
        existing.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(existing)
    return existing