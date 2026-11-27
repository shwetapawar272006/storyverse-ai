"""Story generation service: opening chapters and continuations via the AI provider."""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Story
from app.prompts import story_prompts
from app.services.ai_models import (
    ContinueGeneration,
    OpeningGeneration,
)
from app.services.ai_provider import AIProviderError, BaseProvider, get_provider

logger = logging.getLogger("storyverse.generator")


class StoryGenerationError(RuntimeError):
    def __init__(self, message: str, kind: str = "error", provider: str = "", model: str = ""):
        super().__init__(message)
        self.kind = kind
        self.provider = provider
        self.model = model


class StoryGenerator:
    """Thin orchestration wrapper over the AI provider for chapter prose."""

    def __init__(self, db: Session, provider: Optional[BaseProvider] = None):
        self.db = db
        self._provider = provider

    @property
    def provider(self) -> BaseProvider:
        if self._provider is None:
            self._provider = get_provider()
        return self._provider

    def _wrap(self, exc: AIProviderError) -> StoryGenerationError:
        return StoryGenerationError(
            str(exc),
            kind=exc.kind,
            provider=self.provider.name,
            model=getattr(self.provider, "model", "demo-model"),
        )

    # ------------------------------------------------------------------
    def generate_opening(self, story: Story, chapter_length: str = "medium") -> OpeningGeneration:
        try:
            result = self.provider.generate_structured(
                system_prompt=story_prompts.opening_system_prompt(),
                user_prompt=story_prompts.opening_user_prompt(story, chapter_length),
                response_model=OpeningGeneration,
            )
        except AIProviderError as exc:
            raise self._wrap(exc) from exc
        data = result.data
        # Basic sanity enforcement
        choices = data.get("choices") or []
        if len(choices) < 3:
            logger.warning("Opening returned %d choices; provider output kept as-is", len(choices))
        self.last_result_info = {
            "provider": result.provider,
            "model": result.model,
            "duration_ms": result.duration_ms,
        }
        return OpeningGeneration.model_validate(data)

    # ------------------------------------------------------------------
    def generate_continuation(
        self,
        story: Story,
        memory_context: str,
        interpretation: str,
        plan_prompt: str,
        chapter_number: int,
        chapter_length: str = "medium",
    ) -> ContinueGeneration:
        try:
            result = self.provider.generate_structured(
                system_prompt=story_prompts.continuation_system_prompt(),
                user_prompt=story_prompts.continuation_user_prompt(
                    story, memory_context, interpretation, plan_prompt, chapter_number, chapter_length
                ),
                response_model=ContinueGeneration,
            )
        except AIProviderError as exc:
            raise self._wrap(exc) from exc
        self.last_result_info = {
            "provider": result.provider,
            "model": result.model,
            "duration_ms": result.duration_ms,
        }
        return ContinueGeneration.model_validate(result.data)

    # ------------------------------------------------------------------
    def revise_continuation(
        self,
        draft_prompt: str,
        issues_prompt: str,
    ) -> ContinueGeneration:
        """Bounded revision after a major continuity contradiction."""
        try:
            result = self.provider.generate_structured(
                system_prompt=story_prompts.revision_system_prompt(),
                user_prompt=story_prompts.revision_user_prompt(draft_prompt, issues_prompt),
                response_model=ContinueGeneration,
            )
        except AIProviderError as exc:
            raise self._wrap(exc) from exc
        self.last_result_info = {
            "provider": result.provider,
            "model": result.model,
            "duration_ms": result.duration_ms,
        }
        return ContinueGeneration.model_validate(result.data)

    # ------------------------------------------------------------------
    @property
    def is_demo(self) -> bool:
        return settings.is_demo_provider
