"""Decision analyzer: interprets the user's chosen action via the AI provider."""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Story
from app.prompts import story_prompts
from app.services.ai_models import DecisionInterpretation
from app.services.ai_provider import AIProviderError, BaseProvider, get_provider

logger = logging.getLogger("storyverse.decision")


class DecisionAnalyzer:
    def __init__(self, db: Session, provider: Optional[BaseProvider] = None):
        self.db = db
        self._provider = provider

    @property
    def provider(self) -> BaseProvider:
        if self._provider is None:
            self._provider = get_provider()
        return self._provider

    def interpret(self, story: Story, decision_text: str, recent_context: str) -> DecisionInterpretation:
        try:
            result = self.provider.generate_structured(
                system_prompt=story_prompts.interpretation_system_prompt(),
                user_prompt=story_prompts.interpretation_user_prompt(story, decision_text, recent_context),
                response_model=DecisionInterpretation,
            )
            return DecisionInterpretation.model_validate(result.data)
        except AIProviderError as exc:
            # Non-fatal: fall back to a neutral interpretation so the story can continue.
            logger.warning("Decision interpretation failed (%s); using fallback", exc)
            return DecisionInterpretation(
                interpretation=f"The reader chooses to: {decision_text}",
                consequences="The story continues from this action.",
                tone_shift="",
            )
