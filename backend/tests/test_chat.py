"""
Tests for POST /api/chat and POST /api/switch-role.

All Gemini and ChromaDB calls are auto-mocked via conftest.py fixtures.
"""

import pytest


# ── POST /api/chat ─────────────────────────────────────────────────────────────


def test_chat_default_role(client):
    """A basic chat request with default role should return answer + chunks_used."""
    response = client.post("/api/chat", json={"message": "Hallo!"})
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert data["answer"] == "Mocked AI response"
    assert "role" in data
    assert data["role"] == "main"
    assert "chunks_used" in data
    assert isinstance(data["chunks_used"], int)


def test_chat_explicit_role(client):
    """Chat request with an explicitly set valid role should echo that role back."""
    response = client.post("/api/chat", json={"message": "Trainingsplan?", "role": "fitness"})
    assert response.status_code == 200
    assert response.json()["role"] == "fitness"


def test_chat_invalid_role(client):
    """An unknown role must be rejected with HTTP 400."""
    response = client.post("/api/chat", json={"message": "Hallo!", "role": "hacker"})
    assert response.status_code == 400
    assert "Invalid role" in response.json()["detail"]


def test_chat_all_valid_roles(client):
    """All 5 defined roles must be accepted."""
    valid_roles = ["main", "fitness", "security", "dev", "business"]
    for role in valid_roles:
        resp = client.post("/api/chat", json={"message": "Test", "role": role})
        assert resp.status_code == 200, f"Role '{role}' was unexpectedly rejected"


def test_chat_saves_history(client, test_db):
    """After a chat, RoleHistory for the user should be persisted in the DB."""
    from db import RoleHistory

    client.post(
        "/api/chat",
        json={"message": "Erster Satz", "role": "main", "user_id": "history-test-user"},
    )

    history = test_db.query(RoleHistory).filter_by(role="main").first()
    assert history is not None
    assert len(history.messages) >= 2  # user + assistant
    assert history.messages[0]["role"] == "user"
    assert history.messages[1]["role"] == "assistant"


def test_chat_history_sliding_window(client, test_db):
    """After 6 turns (12 messages), only the last 10 messages must be kept."""
    from db import RoleHistory

    for i in range(6):
        client.post(
            "/api/chat",
            json={"message": f"Message {i}", "role": "dev", "user_id": "sliding-window-user"},
        )

    history = test_db.query(RoleHistory).filter_by(role="dev").first()
    assert history is not None
    assert len(history.messages) <= 10


# ── POST /api/switch-role ──────────────────────────────────────────────────────


def test_switch_role(client):
    """A valid role switch should return the new role in the response."""
    response = client.post(
        "/api/switch-role", json={"new_role": "fitness", "user_id": "switch-test-user"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "switched"
    assert data["new_role"] == "fitness"
    assert data["history_reset"] is False


def test_switch_role_with_reset(client, test_db):
    """Switching role with reset_history=True should clear existing history."""
    from db import RoleHistory, User

    # Send a chat first to create history
    client.post(
        "/api/chat",
        json={"message": "Hallo", "role": "security", "user_id": "reset-test-user"},
    )
    history_before = test_db.query(RoleHistory).filter_by(role="security").first()
    assert history_before is not None and len(history_before.messages) > 0

    # Now switch with reset
    response = client.post(
        "/api/switch-role",
        json={"new_role": "security", "reset_history": True, "user_id": "reset-test-user"},
    )
    assert response.status_code == 200
    assert response.json()["history_reset"] is True

    test_db.refresh(history_before)
    assert history_before.messages == []


def test_switch_role_invalid(client):
    """Switching to an unknown role must be rejected with HTTP 400."""
    response = client.post("/api/switch-role", json={"new_role": "pirate"})
    assert response.status_code == 400
    assert "Invalid role" in response.json()["detail"]
