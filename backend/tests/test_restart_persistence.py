"""Story resumption after backend restart: the same SQLite file is reopened.

Simulates stopping uvicorn (engine dispose) and starting it again (fresh
engine + init_db on the same file) — then verifies every story, chapter,
memory and decision survived, and the story can continue with full recall.
"""
from __future__ import annotations

import tempfile
from pathlib import Path


def test_story_survives_backend_restart(test_db):
    from fastapi.testclient import TestClient

    from app import database as db_mod
    from app.main import app

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "restart.db"
        url = f"sqlite:///{db_path.as_posix()}"

        # ---- first backend run ------------------------------------------
        db_mod.rebind_engine(url)
        with TestClient(app, raise_server_exceptions=False) as c1:
            r = c1.post("/api/stories", json={
                "title": "Persistence Story",
                "theme": "memory that outlives the server",
                "genre": "Fantasy",
            })
            assert r.status_code == 201, r.text
            sid = r.json()["id"]
            assert c1.post(f"/api/stories/{sid}/start").status_code == 200
            assert c1.post(f"/api/stories/{sid}/decisions", json={
                "selected_choice": "Trust the mysterious scientist"
            }).status_code == 200

            first_state = c1.get(f"/api/stories/{sid}").json()
            first_mem = c1.get(f"/api/stories/{sid}/memories").json()
            first_chars = {c["name"] for c in c1.get(f"/api/stories/{sid}/characters").json()}

        # simulate stopping the backend
        db_mod.engine.dispose()

        # ---- second backend run on the SAME sqlite file ------------------
        db_mod.rebind_engine(url)
        with TestClient(app, raise_server_exceptions=False) as c2:
            after = c2.get(f"/api/stories/{sid}").json()
            assert after is not None, "story vanished after restart"
            assert after["current_chapter_number"] == first_state["current_chapter_number"] == 2
            assert after["overall_summary"] == first_state["overall_summary"]
            assert len(c2.get(f"/api/stories/{sid}/memories").json()) >= len(first_mem) > 0
            assert first_chars <= {c["name"] for c in c2.get(f"/api/stories/{sid}/characters").json()}

            # the story can continue after the restart, with full memory
            resp = c2.post(f"/api/stories/{sid}/custom-action", json={
                "custom_action": "Ask Tobin about the warning on the last page"
            })
            assert resp.status_code == 200, resp.text
            assert resp.json()["chapter"]["chapter_number"] == 3

            decisions = c2.get(f"/api/stories/{sid}/decisions").json()
            assert len(decisions) == 2
