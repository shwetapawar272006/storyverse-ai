"""Realtime WebSocket endpoint: streams a chapter as it is generated.

Protocol (JSON messages):
  client -> {"selected_choice": "..."} | {"custom_action": "..."}
  server -> {"type": "status", "step": "memory"|"plan"|"writing", "message": "..."}
            {"type": "token", "text": "..."}        (streamed chapter words)
            {"type": "done", "chapter": {...}, "choices": [...], ...}
            {"type": "error", "message": "..."}

The generation itself runs the SAME canonical StoryAgent pipeline used by the
REST routes (one code path), then the chapter streams token-by-token.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Story
from app.services.story_agent import StoryAgent
from app.services.story_generator import StoryGenerationError

logger = logging.getLogger("storyverse.ws")

router = APIRouter()


def _jsonable(obj: Any) -> Any:
    """Convert datetimes (and nested structures) into JSON-safe values."""
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    return obj


@router.websocket("/ws/stories/{story_id}")
async def stream_story(websocket: WebSocket, story_id: int, db: Session = Depends(get_db)):
    await websocket.accept()
    try:
        payload = await websocket.receive_json()
    except WebSocketDisconnect:
        return

    async def send(event: dict) -> None:
        await websocket.send_json(event)

    story = db.get(Story, story_id)
    if story is None:
        await send({"type": "error", "message": f"Story {story_id} not found"})
        await websocket.close()
        return

    selected_choice = (payload.get("selected_choice") or "").strip() or None
    custom_action = (payload.get("custom_action") or "").strip() or None
    if not selected_choice and not custom_action:
        await send({"type": "error", "message": "Provide selected_choice or custom_action."})
        await websocket.close()
        return

    try:
        await send({"type": "status", "step": "memory", "message": "Retrieving characters, events and memories…"})

        agent = StoryAgent(db)

        def run_pipeline() -> dict:
            return agent.continue_story(
                story, selected_choice=selected_choice, custom_action=custom_action,
                branch_id=story.current_branch_id,
            )

        await send({"type": "status", "step": "plan", "message": "Interpreting the action and planning the chapter…"})
        result = await run_in_threadpool(run_pipeline)

        chapter = result["chapter"]
        await send({"type": "status", "step": "writing", "message": f"Writing “{chapter['title']}”…"})

        tokens = chapter["content"].split(" ")
        buf: list[str] = []
        for i, tok in enumerate(tokens):
            buf.append(tok)
            if len(buf) >= 4 or i == len(tokens) - 1:
                await send({"type": "token", "text": " ".join(buf) + " "})
                buf = []
                await asyncio.sleep(0.012)

        await send({
            "type": "done",
            "chapter": _jsonable(chapter),
            "choices": result["choices"],
            "decision": _jsonable(result.get("decision") or {}),
            "continuity": result.get("continuity"),
            "generation": result.get("generation"),
        })
    except WebSocketDisconnect:
        logger.info("client disconnected mid-stream (story %s)", story_id)
    except (StoryGenerationError, ValueError) as exc:
        await send({"type": "error", "message": str(exc)})
        await websocket.close()
    except Exception as exc:  # noqa: BLE001
        logger.exception("ws stream failed")
        await send({"type": "error", "message": f"Streaming failed: {exc}"})
        await websocket.close()
