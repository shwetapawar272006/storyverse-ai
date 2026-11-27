"""Prompt templates for the storytelling agent.

All prompts request STRICT JSON output matching the schemas in
app.services.ai_provider (json_schema response format when supported).
"""
from __future__ import annotations

from typing import Optional

BASE_RULES = """You are StoryVerse AI, an autonomous interactive storyteller.
Rules you must always follow:
1. Continuity is sacred: never contradict established characters, deaths, locations,
   knowledge, relationships, world rules, or past events.
2. The user's latest decision MUST shape the next chapter. Never ignore it to force a plot.
3. Write rich, evocative prose appropriate to the genre, tone and style requested.
4. Introduce new characters only when they add value; keep recurring cast consistent.
5. End each chapter at a compelling moment and offer 3 or 4 meaningfully DIFFERENT
   next-action choices (different strategies, not paraphrases).
6. Never break the fourth wall; never mention that you are an AI.
7. Keep the story appropriate: no explicit sexual content, no instructions for real harm.
"""

WORD_BUDGET = {"short": "300-450 words", "medium": "450-650 words", "long": "650-850 words"}


def _story_header(story) -> str:
    return (
        f"Story: {story.title}\n"
        f"Theme: {story.theme}\n"
        f"Genre: {story.genre}\n"
        f"Tone: {story.tone or 'author’s choice'}\n"
        f"Writing style: {story.writing_style or 'vivid third person'}\n"
        f"Protagonist: {story.protagonist_description or 'an original protagonist you create'}\n"
        f"Supporting characters: {getattr(story, 'supporting_characters', '') or 'as needed'}\n"
        f"World instructions: {story.world_description or 'invent a fitting world'}\n"
        f"Chapter length target: {WORD_BUDGET.get(getattr(story, 'chapter_length', 'medium'), '450-650 words')}\n"
    )


# ---------------------------------------------------------------------------
# Opening chapter
# ---------------------------------------------------------------------------
def opening_system_prompt() -> str:
    return BASE_RULES + "\nWrite the OPENING chapter of a new story. Respond ONLY with JSON matching the OpeningGeneration schema."


def opening_user_prompt(story, chapter_length: str = "medium") -> str:
    story._chapter_length = chapter_length  # noqa: SLF001 - carried for _story_header
    return (
        _story_header(story)
        + "\nWrite Chapter 1: hook the reader, establish the world and protagonist, "
          "introduce 1-3 memorable supporting characters, plant at least one mystery "
          "or goal, and end on a choice-worthy moment.\n"
          "Provide: chapter_title, premise, overall_summary, content, summary, "
          "important_events, characters_present, new_characters, relationships, "
          "3-4 choices, unresolved_questions, plot_threads, world, foreshadowing."
    )


# ---------------------------------------------------------------------------
# Interpretation of the user's decision
# ---------------------------------------------------------------------------
def interpretation_system_prompt() -> str:
    return (
        "You analyze a reader's chosen action inside an interactive story. "
        "Interpret what the action means in-story and its likely consequences. "
        "Respond ONLY with JSON matching the DecisionInterpretation schema."
    )


def interpretation_user_prompt(story, decision_text: str, recent_context: str) -> str:
    return (
        f"Story: {story.title} ({story.genre}, theme: {story.theme})\n"
        f"Recent story context:\n{recent_context}\n\n"
        f"The reader's action: \"{decision_text}\"\n\n"
        "Provide: interpretation, consequences, tone_shift."
    )


# ---------------------------------------------------------------------------
# Narrative plan
# ---------------------------------------------------------------------------
def planner_system_prompt() -> str:
    return (
        "You are a narrative planner for an interactive story. Given the memory "
        "context and the reader's interpreted action, produce a short plan for the "
        "NEXT chapter. Respond ONLY with JSON matching the NarrativePlanOut schema."
    )


def planner_user_prompt(memory_context_prompt: str, interpretation: str, chapter_number: int) -> str:
    return (
        f"{memory_context_prompt}\n\n"
        f"Reader's interpreted action for chapter {chapter_number}: {interpretation}\n\n"
        "Plan: current_goal, upcoming_story_beats (2-4), character_arcs, "
        "unresolved_conflicts, foreshadowing, pacing_notes."
    )


# ---------------------------------------------------------------------------
# Continuation chapter
# ---------------------------------------------------------------------------
def continuation_system_prompt() -> str:
    return (
        BASE_RULES
        + "\nWrite the NEXT chapter of an ongoing story, faithfully continuing from the "
          "memory context and the reader's action. Respond ONLY with JSON matching the "
          "ContinueGeneration schema."
    )


def continuation_user_prompt(
    story,
    memory_context_prompt: str,
    interpretation: str,
    plan_prompt: str,
    chapter_number: int,
    chapter_length: str = "medium",
) -> str:
    return (
        _story_header(story)
        + f"\nThis is Chapter {chapter_number}. Target length: {WORD_BUDGET.get(chapter_length, '450-650 words')}.\n\n"
          "=== STORY MEMORY (use this, do not contradict it) ===\n"
        + memory_context_prompt
        + f"\n=== READER'S ACTION (must drive this chapter) ===\n{interpretation}\n\n"
          "=== NARRATIVE PLAN ===\n"
        + plan_prompt
        + "\n\nProvide: chapter_title, content, summary, important_events, "
          "characters_present, new_characters, character_updates (for EXISTING characters "
          "whose location/status/knowledge/inventory/aliveness changed), relationships, "
          "3-4 choices, unresolved_questions, plot_thread_updates, world_updates, foreshadowing."
    )


# ---------------------------------------------------------------------------
# Continuity check
# ---------------------------------------------------------------------------
def continuity_system_prompt() -> str:
    return (
        "You are a strict but pragmatic story continuity editor. Compare a drafted "
        "chapter against the established facts. Report only real contradictions of "
        "facts (identity, death, location, knowledge, inventory, relationships, world "
        "rules, past events, or the reader's latest decision). Stylistic variation, "
        "new details, and creative additions are NOT contradictions. Respond ONLY with "
        "JSON matching the ContinuityCheckOut schema."
    )


def continuity_user_prompt(established_facts: str, draft_summary: str, draft_content: str, last_decision: str) -> str:
    return (
        f"=== ESTABLISHED FACTS ===\n{established_facts}\n\n"
        f"=== READER'S LATEST DECISION (must be honored) ===\n{last_decision}\n\n"
        f"=== DRAFTED CHAPTER SUMMARY ===\n{draft_summary}\n\n"
        f"=== DRAFTED CHAPTER TEXT ===\n{draft_content[:6000]}\n\n"
        "Report issues with severity major|minor, a category, description, and the "
        "established_fact that conflicts. Set has_major_contradiction=true only for "
        "severe, story-breaking conflicts."
    )


# ---------------------------------------------------------------------------
# Bounded revision after a major contradiction
# ---------------------------------------------------------------------------
def revision_system_prompt() -> str:
    return (
        BASE_RULES
        + "\nYour previous draft violated established facts. Rewrite the chapter fixing "
          "EVERY major issue while keeping the story compelling and honoring the "
          "reader's action. Respond ONLY with JSON matching the ContinueGeneration schema."
    )


def revision_user_prompt(draft_prompt: str, issues_prompt: str) -> str:
    return (
        f"{draft_prompt}\n\n=== CONTINUITY ISSUES TO FIX ===\n{issues_prompt}\n\n"
        "Return the corrected chapter in the same JSON format."
    )
