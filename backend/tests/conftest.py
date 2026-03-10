"""
Pytest configuration and shared fixtures for AI-Bridge backend tests.

Test DB strategy:
  - Uses a real PostgreSQL database (ai_assistant_test) running via Docker Compose.
  - Required: `docker-compose up -d` must be running before tests.
  - External services (Gemini API, ChromaDB) are always mocked.
"""

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from main import app
from db import Base, get_db

# ── Test Database ──────────────────────────────────────────────────────────────

TEST_DATABASE_URL = (
    "postgresql+psycopg2://assistant:secret@localhost:5432/ai_assistant_test"
)

engine = create_engine(TEST_DATABASE_URL)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create all tables once per test session, drop them at teardown."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def test_db():
    """
    Provide a DB session for each test.
    Rolls back after each test to keep tests isolated.
    """
    connection = engine.connect()
    transaction = connection.begin()
    db = TestingSessionLocal(bind=connection)

    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def client(test_db):
    """FastAPI TestClient wired to the isolated test DB session."""

    def override_get_db():
        try:
            yield test_db
        finally:
            pass  # Rollback handled by test_db fixture

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


# ── External Service Mocks ─────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def mock_gemini():
    """
    Auto-used: patches all Gemini API calls in every test.
    - generate_response → returns a fixed string
    - embed_text        → returns a 768-dim zero vector
    - embed_batch       → returns a list of 768-dim zero vectors
    """
    fake_embedding = [0.0] * 768
    with (
        patch("services.gemini.generate_response", return_value="Mocked AI response") as mock_gen,
        patch("services.gemini.embed_text", return_value=fake_embedding) as mock_embed,
        patch("services.gemini.embed_batch", side_effect=lambda texts: [fake_embedding] * len(texts)) as mock_batch,
        # Also patch where they are imported in routers/services
        patch("routers.chat.generate_response", return_value="Mocked AI response"),
        patch("routers.chat.query_chunks", return_value=[]),
        patch("services.rag.embed_text", return_value=fake_embedding),
        patch("services.rag.embed_batch", side_effect=lambda texts: [fake_embedding] * len(texts)),
    ):
        yield {
            "generate_response": mock_gen,
            "embed_text": mock_embed,
            "embed_batch": mock_batch,
        }


@pytest.fixture(autouse=True)
def mock_chroma():
    """
    Auto-used: patches the ChromaDB collection in every test.
    Returns a MagicMock collection that doesn't need a running ChromaDB.
    """
    mock_collection = MagicMock()
    mock_collection.query.return_value = {"documents": [[]], "ids": [[]], "metadatas": [[]]}
    mock_collection.get.return_value = {"documents": [], "ids": [], "metadatas": []}

    with patch("services.rag.get_collection", return_value=mock_collection):
        yield mock_collection