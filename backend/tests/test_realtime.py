"""Realtime + local-model tests: WebSocket streaming and trained artifacts."""
from __future__ import annotations

import json
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parent.parent / "ml" / "artifacts"


def test_model_artifacts_exist_and_valid():
    ngram_p = ARTIFACTS / "narrative_ngram.json"
    scorer_p = ARTIFACTS / "genre_scorer.json"
    assert ngram_p.exists(), "n-gram model missing — run: python ml/train_markov.py"
    assert scorer_p.exists(), "genre scorer missing — run: python ml/train_scorer.py"

    model = json.loads(ngram_p.read_text())
    assert model["format"] == "storyverse-ngram-v1"
    assert len(model["order2"]) > 10_000, "n-gram model suspiciously small"
    assert len(model["starters"]) >= 50

    scorer = json.loads(scorer_p.read_text())
    assert scorer["format"] == "storyverse-genre-scorer-v1"
    assert len(scorer["labels"]) >= 7  # 8 books cover 7 unique genres
    assert len(scorer["vocab"]) == 4000


def test_local_provider_names_real_protagonist():
    """Placeholder descriptions like 'an original protagonist you create' must
    resolve to a real genre-appropriate name, never 'an original'."""
    from app.services.local_provider import LocalProvider, PromptContext

    provider = LocalProvider()
    ctx = PromptContext(theme="a cursed violin in a flooded town", genre="Horror",
                        title="Dark Strings", target_words=60)
    payload = provider._opening(ctx)
    name = payload["new_characters"][0]["name"]
    assert "original" not in name.lower()
    assert name[0].isupper()
    # the protagonist's name is guaranteed to appear in the generated prose
    assert name.split()[0].lower() in payload["content"].lower()


def test_manifest_records_training_metrics():
    manifest_p = ARTIFACTS / "model_manifest.json"
    assert manifest_p.exists()
    manifest = json.loads(manifest_p.read_text())
    assert manifest["ngram"]["heldout_tokens"] > 0
    assert manifest["ngram"]["heldout_perplexity_proxy"] > 1
    assert 0 < manifest["genre_scorer"]["val_accuracy"] <= 1


def test_local_provider_generates_and_scores():
    from app.services.local_provider import LocalProvider
    from app.services.ai_models import ContinueGeneration, DecisionInterpretation

    provider = LocalProvider()
    assert provider.is_trained()

    result = provider.generate_structured(
        system_prompt="You are StoryVerse AI.",
        user_prompt=(
            "Story: Test Saga\nTheme: a cartographer who maps impossible places\n"
            "Genre: Fantasy\nTone: Mysterious\nWriting style: vivid\n"
            "Protagonist: Elara Voss\n\n"
            "This is Chapter 2. Target length: 300-450 words.\n\n"
            "=== STORY MEMORY (use this, do not contradict it) ===\n"
            "KNOWN CHARACTERS:\n- Elara Voss (protagonist, alive=True)\n- Tobin Grey (ally, alive=True)\n"
            "OPEN PLOT THREADS:\n- The Missing Mentor: her mentor vanished\n\n"
            "=== READER'S ACTION (must drive this chapter) ===\nInvestigate the laboratory\n"
        ),
        response_model=ContinueGeneration,
    )
    data = result.data
    assert result.provider == "local"
    assert len(data["content"].split()) >= 120
    assert len(data["choices"]) == 4
    parsed = ContinueGeneration.model_validate(data)
    assert parsed.chapter_title

    interp = provider.generate_structured(
        system_prompt="x", user_prompt='READER\'S ACTION ===\nOpen the sealed letter\n',
        response_model=DecisionInterpretation,
    )
    assert "open the sealed letter" in interp.data["interpretation"].lower()


def test_genre_scorer_discriminates():
    from app.services.local_provider import LocalProvider

    provider = LocalProvider()
    horror = provider.genre_probs("The vampire crept through the crypt as blood drained from the corpse")
    mystery = provider.genre_probs("The detective examined the clue and interrogated the suspect about the murder")
    assert horror, "scorer returned no probabilities"
    assert mystery, "scorer returned no probabilities"
    assert horror.get("Horror", 0) > 0.05 or max(horror.values()) > 0.2
    assert mystery.get("Mystery", 0) >= max(mystery.values()) * 0.4


def test_model_info_endpoint(client):
    """The model-info endpoint reports the bundled local model status.

    (conftest configures the REST suite with the demo provider; the local
    model status is independent of the configured provider.)
    """
    resp = client.get("/api/model/info")
    assert resp.status_code == 200
    data = resp.json()
    assert data["local_model"]["trained"] is True
    assert data["local_model"]["ngram"]["size_bytes"] > 0
    assert data["local_model"]["manifest"]["genre_scorer"]["val_accuracy"] > 0


def test_websocket_streams_chapter(client, demo_story):
    sid = demo_story["id"]
    assert client.post(f"/api/stories/{sid}/start").status_code == 200

    with client.websocket_connect(f"/ws/stories/{sid}") as ws:
        ws.send_json({"selected_choice": "Investigate his laboratory"})
        events = []
        while True:
            event = ws.receive_json()
            events.append(event)
            if event["type"] in {"done", "error"}:
                break

    kinds = [e["type"] for e in events]
    assert "error" not in kinds, events
    assert kinds[0] == "status"
    assert "token" in kinds
    done = events[-1]
    assert done["chapter"]["chapter_number"] == 2
    assert len(done["chapter"]["content"].split()) > 100
    assert len(done["choices"]) >= 3
    streamed_text = "".join(e["text"] for e in events if e["type"] == "token")
    assert streamed_text.split() == done["chapter"]["content"].split()


def test_websocket_error_paths(client, demo_story):
    # unknown story id
    with client.websocket_connect("/ws/stories/999999") as ws:
        ws.send_json({"selected_choice": "x"})
        event = ws.receive_json()
        assert event["type"] == "error"
    # missing action
    sid = demo_story["id"]
    with client.websocket_connect(f"/ws/stories/{sid}") as ws:
        ws.send_json({})
        event = ws.receive_json()
        assert event["type"] == "error"
