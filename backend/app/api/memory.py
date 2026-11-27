"""Memory & introspection API routes: characters, memories, timeline, relationships,
plot threads, world state, decisions."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Character,
    CharacterRelationship,
    PlotThread,
    Story,
    StoryEvent,
    StoryMemory,
    UserDecision,
    WorldState,
    to_dict,
)

router = APIRouter(prefix="/api/stories", tags=["memory"])


def _get_story_or_404(db: Session, story_id: int) -> Story:
    story = db.get(Story, story_id)
    if story is None:
        raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
    return story


@router.get("/{story_id}/characters", summary="All characters with full profiles")
def list_characters(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    chars = list(db.execute(
        select(Character).where(Character.story_id == story.id).order_by(Character.first_appearance_chapter)
    ).scalars().all())
    return [to_dict(c) for c in chars]


@router.get("/{story_id}/memories", summary="Persistent memories (filterable by type)")
def list_memories(
    story_id: int,
    memory_type: Optional[str] = Query(default=None, pattern="^(working|episodic|semantic|narrative)$"),
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
):
    story = _get_story_or_404(db, story_id)
    stmt = select(StoryMemory).where(StoryMemory.story_id == story.id)
    if memory_type:
        stmt = stmt.where(StoryMemory.memory_type == memory_type)
    stmt = stmt.order_by(StoryMemory.importance_score.desc(), StoryMemory.id.desc()).limit(limit)
    return [to_dict(m) for m in db.execute(stmt).scalars().all()]


@router.get("/{story_id}/timeline", summary="Chronological event timeline")
def get_timeline(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    events = list(db.execute(
        select(StoryEvent).where(StoryEvent.story_id == story.id)
        .order_by(StoryEvent.chronological_position, StoryEvent.id)
    ).scalars().all())
    decisions = list(db.execute(
        select(UserDecision).where(UserDecision.story_id == story.id).order_by(UserDecision.id)
    ).scalars().all())
    timeline = []
    for e in events:
        timeline.append({"kind": "event", **to_dict(e)})
    for d in decisions:
        timeline.append({"kind": "decision", **to_dict(d)})
    timeline.sort(key=lambda item: (
        item.get("chronological_position") or item.get("id") or 0, item.get("id") or 0
    ))
    return timeline


@router.get("/{story_id}/relationships", summary="Character relationship graph data")
def get_relationships(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    rels = list(db.execute(
        select(CharacterRelationship).where(CharacterRelationship.story_id == story.id)
    ).scalars().all())
    chars = {c.id: c.name for c in db.execute(
        select(Character).where(Character.story_id == story.id)
    ).scalars().all()}
    out = []
    for r in rels:
        d = to_dict(r)
        d["source_name"] = chars.get(r.source_character_id, "?")
        d["target_name"] = chars.get(r.target_character_id, "?")
        out.append(d)
    return out


@router.get("/{story_id}/plot-threads", summary="Open and resolved plot threads")
def get_plot_threads(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    threads = list(db.execute(
        select(PlotThread).where(PlotThread.story_id == story.id)
        .order_by(PlotThread.importance_score.desc())
    ).scalars().all())
    return [to_dict(t) for t in threads]


@router.get("/{story_id}/world-state", summary="Current world state for the active branch")
def get_world_state(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    ws = db.execute(
        select(WorldState).where(
            WorldState.story_id == story.id, WorldState.branch_id == story.current_branch_id
        )
    ).scalar_one_or_none()
    if ws is None:
        return {"world_facts": [], "locations": [], "factions": [], "current_conditions": None, "active_conflicts": []}
    return to_dict(ws)


@router.get("/{story_id}/decisions", summary="All recorded reader decisions")
def get_decisions(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    decisions = list(db.execute(
        select(UserDecision).where(UserDecision.story_id == story.id).order_by(UserDecision.id)
    ).scalars().all())
    return [to_dict(d) for d in decisions]
