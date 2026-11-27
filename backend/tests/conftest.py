"""Shared pytest fixtures: temp-file SQLite DB + TestClient (demo provider).

The engine is configured via environment BEFORE any app import binds it.
Each test gets a fresh (empty) database via reset_db(); no module reloading.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Configure BEFORE any app import binds the SQLAlchemy engine.
_TMP = Path(tempfile.mkdtemp(prefix="storyverse-tests-"))
os.environ["AI_PROVIDER"] = "demo"
os.environ["AI_API_KEY"] = ""
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"


@pytest.fixture()
def test_db():
    """Fresh, empty database for each test (tables dropped + recreated)."""
    from app import database as db_mod

    db_mod.reset_db()
    yield db_mod


@pytest.fixture()
def client(test_db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def demo_story(client):
    """A story draft ready to be started (demo provider)."""
    resp = client.post("/api/stories", json={
        "title": "The Test Expedition",
        "theme": "a cartographer who maps impossible places",
        "genre": "Fantasy",
        "tone": "Mysterious and hopeful",
        "writing_style": "Vivid third-person",
        "protagonist_description": "Elara Voss, apprentice cartographer",
        "chapter_length": "short",
    })
    assert resp.status_code == 201, resp.text
    return resp.json()
