"""
Tests for the main FastAPI app entrypoint.
"""


def test_health_check(client):
    """GET /health should return status ok and current version."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.2.0"