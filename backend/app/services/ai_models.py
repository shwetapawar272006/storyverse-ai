"""Pydantic models describing structured AI responses.

Each model is compiled into a strict JSON schema by app.services.ai_provider
so the LLM must answer with validated, predictable JSON.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class Choice(BaseModel):
    label: str = Field(description="Short imperative label of the action, e.g. 'Trust the scientist'")
    description: str = Field(default="", description="One sentence explaining the action")
    consequence_hint: str = Field(default="", description="Possible consequence of this action")


class CharacterExtract(BaseModel):
    name: str
    aliases: List[str] = Field(default_factory=list)
    role: str = Field(default="unknown", description="protagonist|ally|antagonist|neutral|unknown")
    personality: str = ""
    appearance: str = ""
    background: str = ""
    goals: str = ""
    motivations: str = ""
    secrets: str = ""
    current_location: str = ""
    current_status: str = ""
    knowledge_state: str = ""
    inventory: List[str] = Field(default_factory=list)
    is_alive: bool = True


class RelationshipSeed(BaseModel):
    source: str = Field(description="Name of the source character")
    target: str = Field(description="Name of the target character")
    relationship_type: str = Field(default="ally", description="ally|rival|enemy|family|mentor|student|romantic|neutral")
    relationship_strength: float = Field(default=0.5, ge=0.0, le=1.0)
    relationship_history: str = ""


class LocationSeed(BaseModel):
    name: str
    description: str = ""


class WorldSnapshot(BaseModel):
    world_facts: List[str] = Field(default_factory=list)
    locations: List[LocationSeed] = Field(default_factory=list)
    factions: List[str] = Field(default_factory=list)
    current_conditions: str = ""
    active_conflicts: List[str] = Field(default_factory=list)


class PlotThreadSeed(BaseModel):
    title: str
    description: str = ""
    importance_score: float = Field(default=0.5, ge=0.0, le=1.0)
    expected_payoff: str = ""
    clues: List[str] = Field(default_factory=list)


class OpeningGeneration(BaseModel):
    chapter_title: str
    premise: str = Field(description="2-3 sentence story premise")
    overall_summary: str = ""
    content: str = Field(description="Full opening chapter prose")
    summary: str = Field(description="3-4 sentence chapter summary")
    important_events: List[str] = Field(default_factory=list)
    characters_present: List[str] = Field(default_factory=list)
    new_characters: List[CharacterExtract] = Field(default_factory=list)
    relationships: List[RelationshipSeed] = Field(default_factory=list)
    choices: List[Choice] = Field(description="Exactly 3 or 4 next-action choices")
    unresolved_questions: List[str] = Field(default_factory=list)
    plot_threads: List[PlotThreadSeed] = Field(default_factory=list)
    world: WorldSnapshot = Field(default_factory=WorldSnapshot)
    foreshadowing: List[str] = Field(default_factory=list)


class CharacterUpdate(BaseModel):
    name: str = Field(description="Exact name of an existing character")
    current_location: str = ""
    current_status: str = ""
    knowledge_state: str = ""
    is_alive: Optional[bool] = None
    inventory_add: List[str] = Field(default_factory=list)
    personality_add: str = ""


class PlotThreadUpdate(BaseModel):
    title: str = Field(description="Title of an existing plot thread, or a new one to create")
    status: str = Field(default="open", description="open|resolved|abandoned")
    clues_add: List[str] = Field(default_factory=list)
    expected_payoff: str = ""


class ContinueGeneration(BaseModel):
    chapter_title: str
    content: str
    summary: str
    important_events: List[str] = Field(default_factory=list)
    characters_present: List[str] = Field(default_factory=list)
    new_characters: List[CharacterExtract] = Field(default_factory=list)
    character_updates: List[CharacterUpdate] = Field(default_factory=list)
    relationships: List[RelationshipSeed] = Field(default_factory=list)
    choices: List[Choice] = Field(description="Exactly 3 or 4 next-action choices")
    unresolved_questions: List[str] = Field(default_factory=list)
    plot_thread_updates: List[PlotThreadUpdate] = Field(default_factory=list)
    world_updates: WorldSnapshot = Field(default_factory=WorldSnapshot)
    foreshadowing: List[str] = Field(default_factory=list)


class DecisionInterpretation(BaseModel):
    interpretation: str = Field(description="What the user's action means in-story, 1-2 sentences")
    consequences: str = Field(description="Likely narrative consequences, 1-2 sentences")
    tone_shift: str = Field(default="", description="Any tonal shift this action implies")


class NarrativePlanOut(BaseModel):
    current_goal: str = ""
    upcoming_story_beats: List[str] = Field(default_factory=list)
    character_arcs: str = ""
    unresolved_conflicts: List[str] = Field(default_factory=list)
    foreshadowing: List[str] = Field(default_factory=list)
    pacing_notes: str = ""


class ContinuityIssue(BaseModel):
    severity: str = Field(description="major|minor")
    category: str = Field(default="", description="identity|relationship|world_rule|location|knowledge|inventory|event|death|decision|fact")
    description: str
    established_fact: str = ""


class ContinuityCheckOut(BaseModel):
    has_major_contradiction: bool
    issues: List[ContinuityIssue] = Field(default_factory=list)
    overall_assessment: str = ""
