"""Continuity checker: validates a drafted chapter against established facts.

Bounded: at most ONE revision request after a major contradiction; the check
never blocks saving a chapter outright — the conflict is recorded either way.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models import Story
from app.prompts import story_prompts
from app.services.ai_models import ContinuityCheckOut
from app.services.ai_provider import AIProviderError, BaseProvider, get_provider

logger = logging.getLogger("storyverse.continuity")


@dataclass
class ContinuityResult:
    status: str  # passed | revised | conflict_reported | check_failed
    has_major_contradiction: bool = False
    issues: List[dict] = field(default_factory=list)
    assessment: str = ""

    @property
    def validation_status(self) -> str:
        return self.status


class ContinuityChecker:
    def __init__(self, db: Session, provider: Optional[BaseProvider] = None):
        self.db = db
        self._provider = provider

    @property
    def provider(self) -> BaseProvider:
        if self._provider is None:
            self._provider = get_provider()
        return self._provider

    def check(
        self,
        story: Story,
        established_facts: str,
        draft_summary: str,
        draft_content: str,
        last_decision: str,
    ) -> ContinuityCheckOut:
        try:
            result = self.provider.generate_structured(
                system_prompt=story_prompts.continuity_system_prompt(),
                user_prompt=story_prompts.continuity_user_prompt(
                    established_facts, draft_summary, draft_content, last_decision
                ),
                response_model=ContinuityCheckOut,
                temperature=0.1,
                max_retries=1,
            )
            return ContinuityCheckOut.model_validate(result.data)
        except AIProviderError as exc:
            # A failed check must not block the chapter; record and pass.
            logger.warning("Continuity check failed (%s); accepting chapter with note", exc)
            return ContinuityCheckOut(
                has_major_contradiction=False,
                issues=[],
                overall_assessment=f"Continuity check unavailable: {exc}",
            )

    # ------------------------------------------------------------------
    def issues_prompt(self, check: ContinuityCheckOut) -> str:
        lines = []
        for issue in check.issues:
            if issue.severity == "major":
                lines.append(
                    f"- MAJOR [{issue.category}]: {issue.description} "
                    f"(established: {issue.established_fact})"
                )
        for issue in check.issues:
            if issue.severity != "major":
                lines.append(f"- minor [{issue.category}]: {issue.description}")
        return "\n".join(lines) if lines else "- none"

    def has_blocking_issue(self, check: ContinuityCheckOut) -> bool:
        return bool(check.has_major_contradiction)
