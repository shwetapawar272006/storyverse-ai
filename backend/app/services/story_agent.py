"""The autonomous storytelling agent: full orchestration pipeline.

Pipeline for every generation (start or continue):
  1-7.  load story / branch / chapter / characters / memories / decisions / world / threads
  8.    interpret the user's action (DecisionAnalyzer)
  9.    build a narrative plan (NarrativePlanner)
  10.   generate the chapter (StoryGenerator)
  11-14. extract characters/events, update relationships, world, threads, memory
  15.   validate continuity (bounded: one revision max)
  16.   persist everything in ONE transaction
  17.   return the chapter + choices

All DB writes happen inside a single session transaction; if generation fails
the story is left untouched so the user can retry.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import (
    Chapter,
    PlotThread,
    Story,
    StoryBranch,
    to_dict,
)
from app.services.continuity_checker import ContinuityChecker, ContinuityResult
from app.services.decision_analyzer import DecisionAnalyzer
from app.services.memory_manager import MemoryManager
from app.services.narrative_planner import NarrativePlanner
from app.services.story_generator import StoryGenerator

logger = logging.getLogger("storyverse.agent")


class StoryAgent:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    def _core_services(self, story: Story, branch_id: Optional[int]) -> tuple:
        memory = MemoryManager(self.db, story, branch_id)
        generator = StoryGenerator(self.db)
        analyzer = DecisionAnalyzer(self.db)
        planner = NarrativePlanner(self.db)
        checker = ContinuityChecker(self.db)
        return memory, generator, analyzer, planner, checker

    # ------------------------------------------------------------------
    # START: generate the opening chapter
    # ------------------------------------------------------------------
    def start_story(self, story: Story, chapter_length: str = "medium") -> Dict[str, Any]:
        """Generate and persist the opening chapter. Returns chapter payload."""
        if story.current_chapter_number > 0 and story.chapters:
            # Story already started: return the current state (idempotent).
            branch_chapters = MemoryManager(self.db, story).branch_chapters()
            if branch_chapters:
                return {"chapter": to_dict(branch_chapters[-1]), "choices": self._stored_choices(story), "resumed": True}

        self._ensure_main_branch(story)
        memory, generator, analyzer, planner, checker = self._core_services(story, story.current_branch_id)

        opening = generator.generate_opening(story, chapter_length)

        chapter = Chapter(
            story_id=story.id,
            branch_id=story.current_branch_id,
            chapter_number=1,
            title=opening.chapter_title,
            content=opening.content,
            summary=opening.summary,
            important_events=opening.important_events,
            characters_present=opening.characters_present,
            unresolved_questions=opening.unresolved_questions,
            choices=[c.model_dump() for c in opening.choices],
        )
        self.db.add(chapter)
        self.db.flush()

        # -- memory extraction & state updates (opening) -------------------
        self._apply_new_characters(memory, opening.new_characters, 1)
        for rel in opening.relationships:
            src = memory.find_character(rel.source)
            tgt = memory.find_character(rel.target)
            if src and tgt:
                memory.upsert_relationship(src, tgt, rel.relationship_type, rel.relationship_strength, rel.relationship_history)
        for i, evt_text in enumerate(opening.important_events[:6]):
            memory.record_event(
                evt_text, chapter_id=chapter.id, event_type="event",
                involved_characters=opening.characters_present,
                importance_score=0.7 if i == 0 else 0.5, chapter_number=1,
            )
        memory.upsert_world_state(opening.world.model_dump() if opening.world else {})
        self._apply_thread_updates(memory, [
            {"title": t.title, "status": "open", "clues_add": t.clues,
             "expected_payoff": t.expected_payoff, "importance": t.importance_score,
             "description": t.description}
            for t in opening.plot_threads
        ], chapter_number=1)
        memory.add_memory(
            "narrative", f"Chapter 1 \"{opening.chapter_title}\": {opening.summary}",
            chapter_id=chapter.id, importance_score=0.9, valid_from_chapter=1,
        )
        if opening.premise:
            memory.add_memory("narrative", f"Story premise: {opening.premise}", importance_score=0.9, valid_from_chapter=1)
        for f in opening.foreshadowing[:5]:
            memory.add_memory("narrative", f"Foreshadowing: {f}", importance_score=0.6, valid_from_chapter=1)

        story.premise = opening.premise or story.premise
        story.overall_summary = opening.overall_summary or opening.summary
        story.current_chapter_number = 1
        story.status = "ongoing"

        self.db.commit()  # transaction boundary: opening persisted atomically

        return {
            "chapter": to_dict(chapter),
            "choices": [c.model_dump() for c in opening.choices],
            "generation": getattr(generator, "last_result_info", {}),
        }

    # ------------------------------------------------------------------
    # CONTINUE: user made a decision -> generate next chapter
    # ------------------------------------------------------------------
    def continue_story(
        self,
        story: Story,
        selected_choice: Optional[str] = None,
        custom_action: Optional[str] = None,
        branch_id: Optional[int] = None,
        branch_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record the decision, generate the next chapter, persist all state."""
        self._ensure_main_branch(story)
        # Handle branch creation for "alternate outcome" choices
        if branch_name:
            branch = self._create_branch(story, branch_name)
            branch_id = branch.id
            story.current_branch_id = branch.id
        elif branch_id is None:
            branch_id = story.current_branch_id

        memory, generator, analyzer, planner, checker = self._core_services(story, branch_id)
        memory.branch_id = branch_id

        last_chapter = memory.latest_chapter()
        if last_chapter is None:
            raise ValueError("Story has no chapters yet; call /start first.")

        decision_text = (custom_action or selected_choice or "").strip()
        if not decision_text:
            raise ValueError("A decision (selected_choice or custom_action) is required.")

        chapter_number = last_chapter.chapter_number + 1

        # --- steps 8-9: interpret + plan ----------------------------------
        memory_context = memory.build_memory_context(focus_text=decision_text)
        interpretation = analyzer.interpret(story, decision_text, memory_context)
        plan = planner.plan(story, memory_context, interpretation.interpretation, chapter_number, branch_id)

        # --- step 10: generate ---------------------------------------------
        draft = generator.generate_continuation(
            story, memory_context, interpretation.interpretation,
            "\n".join(filter(None, [plan.current_goal, "; ".join(plan.upcoming_story_beats), plan.pacing_notes])),
            chapter_number, story.chapter_length or "medium",
        )

        # --- step 15: continuity check (bounded: 0 or 1 revision) ----------
        established = memory.established_facts_digest()
        check = checker.check(
            story, established, draft.summary, draft.content, decision_text
        )
        validation_status = "passed"
        if checker.has_blocking_issue(check) and not generator.is_demo:
            revision = generator.revise_continuation(
                story_prompts_draft(draft),
                checker.issues_prompt(check),
            )
            draft = revision
            validation_status = "revised"
        elif checker.has_blocking_issue(check):
            validation_status = "conflict_reported"

        # --- steps 11-14, 16: persist everything in one transaction --------
        chapter = Chapter(
            story_id=story.id,
            branch_id=branch_id,
            chapter_number=chapter_number,
            title=draft.chapter_title,
            content=draft.content,
            summary=draft.summary,
            important_events=draft.important_events,
            characters_present=draft.characters_present,
            unresolved_questions=draft.unresolved_questions,
            choices=[c.model_dump() for c in draft.choices],
            continuity_notes=check.overall_assessment or None,
        )
        self.db.add(chapter)
        self.db.flush()

        self._apply_new_characters(memory, draft.new_characters, chapter_number)
        for upd in draft.character_updates:
            memory.update_character_fields(upd.model_dump(), chapter_number)
        for rel in draft.relationships:
            src = memory.find_character(rel.source)
            tgt = memory.find_character(rel.target)
            if src and tgt:
                memory.upsert_relationship(src, tgt, rel.relationship_type, rel.relationship_strength, rel.relationship_history)

        decision = memory.record_decision(
            chapter_id=last_chapter.id,  # decision applies to the chapter where the choice was made
            selected_choice=selected_choice,
            custom_action=custom_action,
            interpretation=interpretation.interpretation,
            consequences=interpretation.consequences,
        )

        for i, evt_text in enumerate(draft.important_events[:6]):
            memory.record_event(
                evt_text, chapter_id=chapter.id, event_type="event",
                involved_characters=draft.characters_present,
                importance_score=0.7 if i == 0 else 0.5, chapter_number=chapter_number,
            )
        memory.upsert_world_state(draft.world_updates.model_dump() if draft.world_updates else {})
        self._apply_thread_updates(memory, [
            {"title": t.title, "status": t.status, "clues_add": t.clues_add,
             "expected_payoff": t.expected_payoff}
            for t in draft.plot_thread_updates
        ], chapter_number=chapter_number)
        memory.add_memory(
            "narrative",
            f"Chapter {chapter_number} \"{draft.chapter_title}\": {draft.summary}",
            chapter_id=chapter.id, importance_score=0.85, valid_from_chapter=chapter_number,
        )
        for f in draft.foreshadowing[:5]:
            memory.add_memory("narrative", f"Foreshadowing: {f}", importance_score=0.6, valid_from_chapter=chapter_number)
        for q in draft.unresolved_questions[:5]:
            memory.add_memory("narrative", f"Unresolved question: {q}", importance_score=0.6, valid_from_chapter=chapter_number)

        # Update story rollups
        story.current_chapter_number = max(story.current_chapter_number, chapter_number)
        story.current_branch_id = branch_id
        story.overall_summary = _update_running_summary(story.overall_summary, chapter_number, draft.summary)

        self.db.commit()

        return {
            "chapter": to_dict(chapter),
            "choices": [c.model_dump() for c in draft.choices],
            "decision": to_dict(decision),
            "interpretation": interpretation.model_dump(),
            "continuity": {"status": validation_status, "issues": [i.model_dump() for i in check.issues]},
            "generation": getattr(generator, "last_result_info", {}),
        }

    # ------------------------------------------------------------------
    # Branching
    # ------------------------------------------------------------------
    def _ensure_main_branch(self, story: Story) -> None:
        """Every story gets a real 'Main Storyline' branch row on first use."""
        if story.current_branch_id is not None:
            return
        main = self.db.query(StoryBranch).filter(
            StoryBranch.story_id == story.id, StoryBranch.parent_branch_id.is_(None)
        ).first()
        if main is None:
            main = StoryBranch(
                story_id=story.id,
                parent_branch_id=None,
                branch_name="Main Storyline",
                divergence_description="The original storyline.",
                is_active=True,
            )
            self.db.add(main)
            self.db.flush()
        else:
            main.is_active = True
        story.current_branch_id = main.id
        self.db.flush()

    def _create_branch(self, story: Story, branch_name: str, divergence: str = ""):
        last = self.db.query(Chapter).filter(
            Chapter.story_id == story.id,
            (Chapter.branch_id == story.current_branch_id) | (Chapter.branch_id.is_(None)),
        ).order_by(Chapter.chapter_number.desc()).first()
        branch = StoryBranch(
            story_id=story.id,
            parent_branch_id=story.current_branch_id,
            originating_chapter_id=last.id if last else None,
            branch_name=branch_name,
            divergence_description=divergence or f"Alternate timeline created from chapter {last.chapter_number if last else 0}.",
            is_active=True,
        )
        self.db.add(branch)
        # deactivate other branches of this story
        for b in story.branches:
            b.is_active = False
        self.db.flush()
        story.current_branch_id = branch.id
        return branch

    def create_branch_explicit(self, story: Story, branch_name: str, divergence: str = ""):
        branch = self._create_branch(story, branch_name, divergence)
        self.db.commit()
        return branch

    def activate_branch(self, story: Story, branch_id: int):
        branch = self.db.get(StoryBranch, branch_id)
        if branch is None or branch.story_id != story.id:
            raise ValueError("Branch not found for this story.")
        for b in story.branches:
            b.is_active = (b.id == branch_id)
        story.current_branch_id = branch_id
        self.db.commit()
        return branch

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    def _apply_new_characters(self, memory: MemoryManager, new_characters, chapter_number: int) -> None:
        for payload in new_characters:
            data = payload.model_dump() if hasattr(payload, "model_dump") else dict(payload)
            memory.upsert_character(data, chapter_number)

    def _apply_thread_updates(self, memory: MemoryManager, updates: List[dict], chapter_number: int) -> None:
        for upd in updates:
            title = (upd.get("title") or "").strip()
            if not title:
                continue
            thread = self.db.query(PlotThread).filter(
                PlotThread.story_id == story_id_of(memory), PlotThread.title == title
            ).first()
            if thread is None:
                thread = PlotThread(
                    story_id=memory.story.id,
                    branch_id=memory.branch_id,
                    title=title,
                    description=upd.get("description", ""),
                    introduced_chapter=chapter_number,
                )
                self.db.add(thread)
            status = upd.get("status") or "open"
            if status in {"open", "resolved", "abandoned"}:
                thread.status = status
            if upd.get("description"):
                thread.description = upd["description"]
            if upd.get("expected_payoff"):
                thread.expected_payoff = upd["expected_payoff"]
            if "importance" in upd and upd["importance"] is not None:
                thread.importance_score = float(upd["importance"])
            clues = upd.get("clues_add") or []
            if clues:
                merged = list(thread.clues or [])
                for c in clues:
                    if c and c not in merged:
                        merged.append(c)
                thread.clues = merged
        self.db.flush()

    def _stored_choices(self, story: Story) -> List[Dict[str, Any]]:
        """Choices stored on the latest visible chapter (survive reloads/restarts)."""
        chapters = MemoryManager(self.db, story).branch_chapters()
        last = chapters[-1] if chapters else None
        return list(last.choices or []) if last and last.choices else []


# Late imports to avoid circular dependency issues
def story_prompts_draft(draft) -> str:
    from app.prompts.story_prompts import continuation_system_prompt  # noqa: PLC0415
    return (
        "Draft chapter to fix:\n"
        f"TITLE: {draft.chapter_title}\n\nCONTENT:\n{draft.content}\n\n"
        f"SUMMARY: {draft.summary}"
    )


def _update_running_summary(current: Optional[str], chapter_number: int, chapter_summary: str) -> str:
    """Keep a rolling story summary (last ~6 chapters) for context bounds."""
    entry = f"Ch.{chapter_number}: {chapter_summary}"
    if not current:
        return entry
    entries = [e for e in current.split("\n") if e.strip().startswith("Ch.")]
    entries.append(entry)
    trimmed = entries[-6:]
    if current.strip() and not current.strip().startswith("Ch."):
        return current.strip() + "\n" + "\n".join(trimmed)
    return "\n".join(trimmed)


def story_id_of(memory: MemoryManager) -> int:
    return memory.story.id
