"""
Tests for GET /api/memory, PATCH /api/memory, POST /api/onboarding,
GET /api/memory/summary/{role}, PATCH /api/memory/summary.

DB wired via conftest.py. No external services needed.
"""

import pytest
from services.memory import generate_core_memory_from_profile


# ── GET /api/memory ────────────────────────────────────────────────────────────


def test_get_memory_creates_user(client):
    """GET /api/memory should auto-create a dev user and return an empty core_memory."""
    response = client.get("/api/memory", params={"user_id": "mem-test-user"})
    assert response.status_code == 200
    data = response.json()
    assert "core_memory" in data
    assert "user_id" in data
    assert isinstance(data["core_memory"], str)


def test_get_memory_idempotent(client):
    """Two calls with the same user_id must return the same user_id each time."""
    r1 = client.get("/api/memory", params={"user_id": "idempotent-user"})
    r2 = client.get("/api/memory", params={"user_id": "idempotent-user"})
    assert r1.json()["user_id"] == r2.json()["user_id"]


# ── PATCH /api/memory ──────────────────────────────────────────────────────────


def test_patch_memory(client):
    """PATCH /api/memory should update and return the new core_memory text."""
    new_memory = "Ich bin ein Test-User. Ich programmiere in Python."
    response = client.patch(
        "/api/memory",
        json={"core_memory": new_memory, "user_id": "patch-mem-user"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["core_memory"] == new_memory
    assert data["status"] == "updated"


def test_patch_memory_persists(client):
    """After PATCH, GET /api/memory should reflect the updated value."""
    user_id = "persist-mem-user"
    new_memory = "Persistenz Test"
    client.patch("/api/memory", json={"core_memory": new_memory, "user_id": user_id})

    get_response = client.get("/api/memory", params={"user_id": user_id})
    assert get_response.json()["core_memory"] == new_memory


# ── POST /api/onboarding ───────────────────────────────────────────────────────


def test_onboarding_creates_core_memory(client):
    """POST /api/onboarding should generate a non-empty core_memory from profile."""
    payload = {
        "user_id": "onboarding-user",
        "name": "Max",
        "beruf": "Full-Stack Entwickler",
        "ziele": ["Abnehmen", "Startup gründen"],
        "training": "4x pro Woche Kraft",
        "kommunikationsstil": "direkt",
    }
    response = client.post("/api/onboarding", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "onboarding_complete"
    assert "Max" in data["core_memory"]
    assert "Full-Stack Entwickler" in data["core_memory"]
    assert len(data["core_memory"]) > 20


def test_onboarding_saves_profile(client):
    """After onboarding, GET /api/memory should contain the profile data."""
    user_id = "onboarding-profile-user"
    client.post(
        "/api/onboarding",
        json={"user_id": user_id, "name": "Anna", "beruf": "Designer"},
    )
    get_response = client.get("/api/memory", params={"user_id": user_id})
    assert get_response.json()["profile"]["beruf"] == "Designer"


# ── GET + PATCH /api/memory/summary/{role} ─────────────────────────────────────


def test_get_summary_empty_for_new_user(client):
    """A fresh user should have an empty summary for any role."""
    response = client.get(
        "/api/memory/summary/fitness", params={"user_id": "fresh-summary-user"}
    )
    assert response.status_code == 200
    assert response.json()["summary"] == ""


def test_update_and_get_summary(client):
    """PATCH /api/memory/summary then GET should return the saved summary."""
    user_id = "summary-update-user"
    summary_text = "User hat 3 Wochen Bench Press 80kg trainiert."

    patch_resp = client.patch(
        "/api/memory/summary",
        json={"user_id": user_id, "role": "fitness", "summary": summary_text},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "updated"

    get_resp = client.get("/api/memory/summary/fitness", params={"user_id": user_id})
    assert get_resp.json()["summary"] == summary_text


# ── Unit Tests: generate_core_memory_from_profile ─────────────────────────────


def test_generate_core_memory_contains_name():
    """Generated memory must always contain the user's name."""
    result = generate_core_memory_from_profile({"name": "Lena"})
    assert "Lena" in result


def test_generate_core_memory_all_fields():
    """All provided profile fields should appear in the generated memory."""
    profile = {
        "name": "Tom",
        "beruf": "Entwickler",
        "ziele": ["Gesundheit", "Wachstum"],
        "training": "3x Woche",
        "kommunikationsstil": "locker",
        "familie": "verheiratet",
        "projekte": ["AI-Bridge"],
    }
    result = generate_core_memory_from_profile(profile)
    assert "Entwickler" in result
    assert "Gesundheit" in result
    assert "AI-Bridge" in result


def test_generate_core_memory_empty_profile():
    """An empty profile should not crash — returns at minimum the header line."""
    result = generate_core_memory_from_profile({})
    assert isinstance(result, str)
    assert len(result) > 0
