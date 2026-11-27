"""API-level end-to-end tests using the demo provider (no real AI calls)."""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"]


def test_ai_health_demo_mode(client):
    resp = client.get("/api/health/ai")
    data = resp.json()
    assert resp.status_code == 200
    assert data["demo_mode"] is True
    assert "DEMONSTRATION" in data["message"].upper()


def test_story_crud(client, demo_story):
    sid = demo_story["id"]
    # read
    got = client.get(f"/api/stories/{sid}").json()
    assert got["title"] == "The Test Expedition"
    # list + search + genre filter
    assert any(s["id"] == sid for s in client.get("/api/stories").json())
    assert any(s["id"] == sid for s in client.get("/api/stories", params={"q": "expedition"}).json())
    assert any(s["id"] == sid for s in client.get("/api/stories", params={"genre": "Fantasy"}).json())
    assert client.get("/api/stories", params={"genre": "Horror"}).json() == []
    # patch
    patched = client.patch(f"/api/stories/{sid}", json={"title": "Renamed"}).json()
    assert patched["title"] == "Renamed"
    client.patch(f"/api/stories/{sid}", json={"title": "The Test Expedition"})
    # validation errors
    assert client.post("/api/stories", json={"title": "", "theme": "x"}).status_code == 422
    assert client.post("/api/stories", json={"title": "T", "theme": "ok theme", "genre": "Nope"}).status_code == 422
    assert client.get("/api/stories/999999").status_code == 404


def test_start_generates_chapter_and_characters(client, demo_story):
    sid = demo_story["id"]
    resp = client.post(f"/api/stories/{sid}/start")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["latest_chapter"]["chapter_number"] == 1
    assert len(data["latest_chapter"]["content"]) > 200
    assert len(data["latest_chapter"]["choices"]) >= 3

    chars = client.get(f"/api/stories/{sid}/characters").json()
    names = {c["name"] for c in chars}
    assert "Elara Voss" in names and "Tobin Grey" in names
    assert chars[0]["first_appearance_chapter"] == 1

    memories = client.get(f"/api/stories/{sid}/memories").json()
    types = {m["memory_type"] for m in memories}
    assert {"episodic", "semantic", "narrative"} <= types


def test_start_is_idempotent(client, demo_story):
    sid = demo_story["id"]
    first = client.post(f"/api/stories/{sid}/start").json()
    second = client.post(f"/api/stories/{sid}/start").json()
    assert first["latest_chapter"]["id"] == second["latest_chapter"]["id"]


def test_decision_generates_next_chapter_and_updates_memory(client, demo_story):
    sid = demo_story["id"]
    client.post(f"/api/stories/{sid}/start")
    resp = client.post(f"/api/stories/{sid}/decisions", json={
        "selected_choice": "Investigate his laboratory"
    })
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["chapter"]["chapter_number"] == 2

    decisions = client.get(f"/api/stories/{sid}/decisions").json()
    assert len(decisions) == 1
    assert decisions[0]["selected_choice"] == "Investigate his laboratory"
    assert decisions[0]["interpretation"]

    timeline = client.get(f"/api/stories/{sid}/timeline").json()
    kinds = {item["kind"] for item in timeline}
    assert "event" in kinds and "decision" in kinds


def test_custom_action_flow(client, demo_story):
    sid = demo_story["id"]
    client.post(f"/api/stories/{sid}/start")
    resp = client.post(f"/api/stories/{sid}/custom-action", json={
        "custom_action": "Quietly pocket the copied map page and leave the archives"
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["chapter"]["chapter_number"] == 2
    assert client.post(f"/api/stories/{sid}/custom-action", json={"custom_action": "x"}).status_code == 422


def test_memory_and_world_endpoints(client, demo_story):
    sid = demo_story["id"]
    client.post(f"/api/stories/{sid}/start")
    for endpoint in ("memories", "timeline", "relationships", "plot-threads", "world-state", "characters"):
        resp = client.get(f"/api/stories/{sid}/{endpoint}")
        assert resp.status_code == 200, endpoint
    ws = client.get(f"/api/stories/{sid}/world-state").json()
    assert ws["locations"], "world state locations must be recorded"


def test_branch_flow_preserves_original(client, demo_story):
    sid = demo_story["id"]
    client.post(f"/api/stories/{sid}/start")
    before = client.get(f"/api/stories/{sid}/chapters").json()
    assert len(before) == 1

    # create alternate branch
    branch = client.post(f"/api/stories/{sid}/branches", json={
        "branch_name": "What if she ran?",
        "divergence_description": "Elara flees the archives instead.",
    }).json()
    assert branch["is_active"] is True

    # generate a chapter on the branch
    resp = client.post(f"/api/stories/{sid}/decisions", json={
        "selected_choice": "Run to the harbour", "branch_name": None
    })
    assert resp.status_code == 200, resp.text
    branch_chapters = client.get(f"/api/stories/{sid}/chapters").json()
    assert len(branch_chapters) == 2  # shared ch1 + branch ch2

    # switch back to main: branch ch2 must NOT appear, original untouched
    main_branch_id = branch["parent_branch_id"]
    client.post(f"/api/stories/{sid}/branches/{main_branch_id}/activate")
    main_chapters = client.get(f"/api/stories/{sid}/chapters").json()
    assert len(main_chapters) == 1
    assert main_chapters[0]["id"] == before[0]["id"]

    branches = client.get(f"/api/stories/{sid}/branches").json()
    assert len(branches) == 2
    assert {b["chapter_count"] for b in branches} == {1, 2}


def test_export_txt_and_pdf(client, demo_story):
    sid = demo_story["id"]
    client.post(f"/api/stories/{sid}/start")
    txt = client.get(f"/api/stories/{sid}/export", params={"format": "txt"})
    assert txt.status_code == 200
    assert "THE TEST EXPEDITION" in txt.text.upper()
    assert "Chapter 1" in txt.text

    pdf = client.get(f"/api/stories/{sid}/export", params={"format": "pdf"})
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:5] == b"%PDF-"


def test_delete_story(client, demo_story):
    sid = demo_story["id"]
    assert client.delete(f"/api/stories/{sid}").json()["deleted"] is True
    assert client.get(f"/api/stories/{sid}").status_code == 404
