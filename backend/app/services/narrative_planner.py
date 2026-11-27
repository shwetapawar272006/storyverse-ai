"""Narrative planner: builds a short plan for the next chapter before generation."""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models import NarrativePlan, Story
from app.prompts import story_prompts
from app.services.ai_models import NarrativePlanOut
from app.services.ai_provider import AIProviderError, BaseProvider, get_provider

logger = logging.getLogger("storyverse.planner")


class NarrativePlanner:
    def __init__(self, db: Session, provider: Optional[BaseProvider] = None):
        self.db = db
        self._provider = provider

    @property
    def provider(self) -> BaseProvider:
        if self._provider is None:
            self._provider = get_provider()
        return self._provider

    def plan(
        self,
        story: Story,
        memory_context: str,
        interpretation: str,
        chapter_number: int,
        branch_id: int | None = None,
    ) -> NarrativePlanOut:
        try:
            result = self.provider.generate_structured(
                system_prompt=story_prompts.planner_system_prompt(),
                user_prompt=story_prompts.planner_user_prompt(memory_context, interpretation, chapter_number),
                response_model=NarrativePlanOut,
            )
            plan_out = NarrativePlanOut.model_validate(result.data)
            self._persist(story, branch_id, plan_out)
            return plan_out
        except AIProviderError as exc:
            # Non-fatal: continue with a lightweight default plan.
            logger.warning("Narrative planning failed (%s); using default plan", exc)
            return NarrativePlanOut(
                current_goal="Continue the story faithfully from the reader's action.",
                upcoming_story_beats=["Respond to the reader's action", "Advance one open plot thread"],
                character_arcs="",
                unresolved_conflicts=[],
                foreshadowing=[],
                pacing_notes="",
            )

    def _persist(self, story: Story, branch_id: Optional[int], plan: NarrativePlanOut) -> None:
        from sqlalchemy import select

        stmt = select(NarrativePlan).where(
            NarrativePlan.story_id == story.id,
            NarrativePlan.branch_id == branch_id if branch_id is not None else NarrativePlan.branch_id.is_(None),
        )
        row = self.db.execute(stmt).scalar_one_or_none()
        if row is None:
            row = NarrativePlan(story_id=story.id, branch_id=branch_id)
            self.db.add(row)
        row.current_goal = plan.current_goal
        row.upcoming_story_beats = plan.upcoming_story_beats
        row.character_arcs = plan.character_arcs
        row.unresolved_conflicts = plan.unresolved_conflicts
        row.foreshadowing = plan.foreshadowing
        row.pacing_notes = plan.pacing_notes
        self.db.flush()
