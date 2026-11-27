"""Story API routes: CRUD, generation, decisions, branches, export."""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Chapter,
    Character,
    Story,
    StoryBranch,
    UserDecision,
    to_dict,
)
from app.schemas import (
    BranchCreate,
    ChapterOut,
    CustomActionInput,
    DecisionInput,
    StoryCreate,
    StoryOut,
    StoryUpdate,
)
from app.services.story_agent import StoryAgent
from app.services.story_generator import StoryGenerationError

logger = logging.getLogger("storyverse.api.stories")

router = APIRouter(prefix="/api/stories", tags=["stories"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get_story_or_404(db: Session, story_id: int) -> Story:
    story = db.get(Story, story_id)
    if story is None:
        raise HTTPException(status_code=404, detail=f"Story {story_id} not found")
    return story


def _story_to_out(story: Story) -> dict:
    data = to_dict(story)
    data["chapter_count"] = len(story.chapters)
    data["character_count"] = len(story.characters)
    return data


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
@router.get("", summary="List all stories")
def list_stories(
    q: Optional[str] = Query(default=None, description="Search in title/theme"),
    genre: Optional[str] = Query(default=None, description="Filter by genre"),
    db: Session = Depends(get_db),
):
    stmt = select(Story).order_by(Story.updated_at.desc())
    stories = list(db.execute(stmt).scalars().all())
    if q:
        needle = q.lower()
        stories = [s for s in stories if needle in s.title.lower() or needle in (s.theme or "").lower()]
    if genre:
        stories = [s for s in stories if s.genre.lower() == genre.lower()]
    return [_story_to_out(s) for s in stories]


@router.post("", status_code=201, summary="Create a new story (draft)")
def create_story(payload: StoryCreate, db: Session = Depends(get_db)):
    story = Story(
        title=payload.title.strip(),
        theme=payload.theme.strip(),
        genre=payload.genre,
        tone=payload.tone,
        writing_style=payload.writing_style,
        protagonist_description=payload.protagonist_description,
        supporting_characters=payload.supporting_characters,
        world_description=payload.world_description,
        chapter_length=payload.chapter_length or "medium",
        user_id=payload.user_id,
        status="draft",
    )
    db.add(story)
    db.commit()
    db.refresh(story)
    return _story_to_out(story)


@router.get("/{story_id}", summary="Get a story with chapters and choices context")
def get_story(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    data = _story_to_out(story)
    from app.services.memory_manager import MemoryManager

    chapters = MemoryManager(db, story).branch_chapters()
    data["chapters"] = [to_dict(c) for c in chapters]
    last = chapters[-1] if chapters else None
    data["latest_chapter"] = to_dict(last) if last else None
    data["branches"] = [to_dict(b) for b in story.branches]
    return data


@router.patch("/{story_id}", summary="Update story metadata")
def update_story(story_id: int, payload: StoryUpdate, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    for field_name, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(story, field_name, value)
    db.commit()
    db.refresh(story)
    return _story_to_out(story)


@router.delete("/{story_id}", summary="Delete a story and all its data")
def delete_story(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    db.delete(story)
    db.commit()
    return {"deleted": True, "story_id": story_id}


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
@router.post("/{story_id}/start", summary="Generate the opening chapter with AI")
def start_story(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    if story.status == "ongoing" and story.current_chapter_number > 0:
        # already started; return latest chapter (idempotent)
        return get_story(story_id, db)
    agent = StoryAgent(db)
    chapter_length = story.chapter_length or "medium"
    try:
        result = agent.start_story(story, chapter_length)
    except StoryGenerationError as exc:
        db.rollback()
        detail = {
            "error": str(exc),
            "kind": exc.kind,
            "help": (
                "The AI provider could not be reached. Check backend/.env: "
                "AI_PROVIDER, AI_API_KEY, AI_MODEL — then restart the backend. "
                "Or set AI_PROVIDER=demo for demonstration mode."
            ),
        }
        status_code = 502 if exc.kind in {"auth", "quota", "network", "timeout"} else 500
        raise HTTPException(status_code=status_code, detail=detail)
    return get_story(story_id, db)


@router.post("/{story_id}/continue", summary="Continue the story (no new decision; nudges plot)")
def continue_story(story_id: int, db: Session = Depends(get_db)):
    """Continue with the default implied action 'continue the current scene'."""
    story = _get_story_or_404(db, story_id)
    agent = StoryAgent(db)
    try:
        agent.continue_story(story, selected_choice="Continue the story naturally from here", branch_id=story.current_branch_id)
    except (StoryGenerationError, ValueError) as exc:
        db.rollback()
        raise HTTPException(status_code=502 if isinstance(exc, StoryGenerationError) else 400, detail={
            "error": str(exc),
            "kind": getattr(exc, "kind", "bad_request"),
        })
    return get_story(story_id, db)


@router.post("/{story_id}/decisions", summary="Record a choice and generate the next chapter")
def record_decision(story_id: int, payload: DecisionInput, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    if not payload.selected_choice:
        raise HTTPException(status_code=422, detail="selected_choice is required")
    agent = StoryAgent(db)
    try:
        result = agent.continue_story(
            story,
            selected_choice=payload.selected_choice,
            branch_id=story.current_branch_id,
            branch_name=payload.branch_name,
        )
    except StoryGenerationError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail={
            "error": str(exc), "kind": exc.kind,
            "help": "AI generation failed. Your story and previous chapters are safe. Fix backend/.env and retry.",
        })
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    return result


@router.post("/{story_id}/custom-action", summary="Record a custom action and generate the next chapter")
def custom_action(story_id: int, payload: CustomActionInput, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    agent = StoryAgent(db)
    try:
        result = agent.continue_story(
            story,
            custom_action=payload.custom_action,
            branch_id=story.current_branch_id,
            branch_name=payload.branch_name,
        )
    except StoryGenerationError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail={
            "error": str(exc), "kind": exc.kind,
            "help": "AI generation failed. Your story and previous chapters are safe. Fix backend/.env and retry.",
        })
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    return result


# ---------------------------------------------------------------------------
# Branches
# ---------------------------------------------------------------------------
@router.post("/{story_id}/branches", status_code=201, summary="Create an alternate branch")
def create_branch(story_id: int, payload: BranchCreate, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    agent = StoryAgent(db)
    branch = agent.create_branch_explicit(story, payload.branch_name, payload.divergence_description or "")
    return to_dict(branch)


@router.get("/{story_id}/branches", summary="List branches")
def list_branches(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    by_id = {b.id: b for b in story.branches}
    out = []
    for b in story.branches:
        d = to_dict(b)
        # Chapters visible when this branch is active: its own + ancestors' + shared trunk
        chain = {b.id}
        parent_id = b.parent_branch_id
        while parent_id and parent_id not in chain:
            chain.add(parent_id)
            parent = by_id.get(parent_id)
            if parent is None:
                break
            parent_id = parent.parent_branch_id
        d["chapter_count"] = len([c for c in story.chapters if c.branch_id in chain or c.branch_id is None])
        out.append(d)
    return out


@router.post("/{story_id}/branches/{branch_id}/activate", summary="Switch the active branch")
def activate_branch(story_id: int, branch_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    agent = StoryAgent(db)
    try:
        branch = agent.activate_branch(story, branch_id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc))
    return to_dict(branch)


# ---------------------------------------------------------------------------
# Chapters
# ---------------------------------------------------------------------------
@router.get("/{story_id}/chapters", summary="List chapters (visible from the active branch)")
def list_chapters(story_id: int, db: Session = Depends(get_db)):
    story = _get_story_or_404(db, story_id)
    from app.services.memory_manager import MemoryManager

    return [to_dict(c) for c in MemoryManager(db, story).branch_chapters()]


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
@router.get("/{story_id}/export", summary="Export the story as txt or pdf")
def export_story(story_id: int, format: str = Query(default="txt", pattern="^(txt|pdf)$"), db: Session = Depends(get_db)):
    from app.services.export_service import export_pdf, export_txt

    story = _get_story_or_404(db, story_id)
    safe_name = "".join(ch for ch in story.title if ch.isalnum() or ch in " -_").strip() or "story"
    if format == "pdf":
        try:
            data = export_pdf(db, story)
        except Exception as exc:
            logger.exception("PDF export failed")
            raise HTTPException(status_code=500, detail=f"PDF export failed: {exc}")
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
        )
    data = export_txt(db, story)
    return Response(
        content=data,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.txt"'},
    )
