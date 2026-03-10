"""
Unit tests for the SQLAlchemy CRUD helpers in db.py.

These tests run directly against the test PostgreSQL DB (via conftest.py)
without the HTTP layer — testing the data layer in isolation.
"""

import uuid
import pytest
from db import (
    User,
    RoleHistory,
    RoleSummary,
    get_or_create_user,
    get_role_history,
    upsert_role_history,
    get_role_summary,
    upsert_role_summary,
)


# ── get_or_create_user ────────────────────────────────────────────────────────


def test_get_or_create_user_creates_new(test_db):
    """First call with a new clerk_id must create and persist a User."""
    user = get_or_create_user(test_db, clerk_id="new-clerk-id", name="Neu")
    assert user.id is not None
    assert user.clerk_id == "new-clerk-id"
    assert user.name == "Neu"


def test_get_or_create_user_idempotent(test_db):
    """Two calls with the same clerk_id must return the same User (same UUID)."""
    user_a = get_or_create_user(test_db, clerk_id="same-clerk-id")
    user_b = get_or_create_user(test_db, clerk_id="same-clerk-id")
    assert user_a.id == user_b.id


def test_get_or_create_user_default_values(test_db):
    """A new user should start with empty core_memory and empty profile_json."""
    user = get_or_create_user(test_db, clerk_id="default-values-user")
    assert user.core_memory == ""
    assert user.profile_json == {}


# ── get_role_history ──────────────────────────────────────────────────────────


def test_get_role_history_none_for_new_user(test_db):
    """A fresh user should have no role history → returns None."""
    user = get_or_create_user(test_db, clerk_id="no-history-user")
    history = get_role_history(test_db, user.id, "main")
    assert history is None


def test_get_role_history_isolation_by_role(test_db):
    """History for role 'fitness' must not appear when querying role 'dev'."""
    user = get_or_create_user(test_db, clerk_id="role-isolation-user")
    messages = [{"role": "user", "content": "Trainingsplan", "timestamp": "2026-01-01"}]
    upsert_role_history(test_db, user.id, "fitness", messages)

    dev_history = get_role_history(test_db, user.id, "dev")
    assert dev_history is None


# ── upsert_role_history ───────────────────────────────────────────────────────


def test_upsert_role_history_creates_entry(test_db):
    """Upserting history for a new role must create a RoleHistory entry."""
    user = get_or_create_user(test_db, clerk_id="upsert-history-user")
    messages = [{"role": "user", "content": "Hello", "timestamp": "2026-01-01"}]

    history = upsert_role_history(test_db, user.id, "main", messages)
    assert history is not None
    assert history.role == "main"
    assert len(history.messages) == 1


def test_upsert_role_history_updates_existing(test_db):
    """Second upsert with more messages must update the existing entry in place."""
    user = get_or_create_user(test_db, clerk_id="update-history-user")
    msgs_v1 = [{"role": "user", "content": "First", "timestamp": "2026-01-01"}]
    msgs_v2 = [
        {"role": "user", "content": "First", "timestamp": "2026-01-01"},
        {"role": "assistant", "content": "Reply", "timestamp": "2026-01-01"},
    ]

    upsert_role_history(test_db, user.id, "main", msgs_v1)
    history = upsert_role_history(test_db, user.id, "main", msgs_v2)

    assert len(history.messages) == 2
    # Only one DB entry for this role
    count = test_db.query(RoleHistory).filter_by(user_id=user.id, role="main").count()
    assert count == 1


def test_upsert_role_history_sliding_window(test_db):
    """With max_messages=5, only the last 5 messages must be kept."""
    user = get_or_create_user(test_db, clerk_id="sliding-window-db-user")
    all_messages = [
        {"role": "user", "content": f"msg {i}", "timestamp": "2026-01-01"}
        for i in range(12)
    ]

    history = upsert_role_history(test_db, user.id, "main", all_messages, max_messages=5)
    assert len(history.messages) == 5
    # Must be the LAST 5 messages
    assert history.messages[0]["content"] == "msg 7"
    assert history.messages[-1]["content"] == "msg 11"


# ── upsert_role_summary ───────────────────────────────────────────────────────


def test_upsert_role_summary_creates_entry(test_db):
    """First upsert for a role must create a RoleSummary entry."""
    user = get_or_create_user(test_db, clerk_id="summary-create-user")
    summary = upsert_role_summary(test_db, user.id, "fitness", "5 Wochen Kraft-Training.")

    assert summary is not None
    assert summary.summary == "5 Wochen Kraft-Training."
    assert summary.role == "fitness"


def test_upsert_role_summary_updates_existing(test_db):
    """Second upsert must update the text, not create a duplicate."""
    user = get_or_create_user(test_db, clerk_id="summary-update-user")
    upsert_role_summary(test_db, user.id, "fitness", "Alte Summary")
    updated = upsert_role_summary(test_db, user.id, "fitness", "Neue Summary")

    assert updated.summary == "Neue Summary"
    count = test_db.query(RoleSummary).filter_by(user_id=user.id, role="fitness").count()
    assert count == 1


def test_get_role_summary_none_for_new_user(test_db):
    """A fresh user should have no summary for any role → returns None."""
    user = get_or_create_user(test_db, clerk_id="no-summary-user")
    summary = get_role_summary(test_db, user.id, "security")
    assert summary is None
