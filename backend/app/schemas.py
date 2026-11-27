"""Pydantic request/response schemas with validation."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

ALLOWED_GENRES = {
    "Fantasy", "Mystery", "Horror", "Science Fiction", "Romance",
    "Adventure", "Thriller", "Historical Fiction",
}


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------
class StoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    theme: str = Field(min_length=3, max_length=2000)
    genre: str = Field(default="Fantasy")
    tone: Optional[str] = Field(default="Mysterious and hopeful", max_length=120)
    writing_style: Optional[str] = Field(default="Vivid third-person", max_length=120)
    protagonist_description: Optional[str] = Field(default=None, max_length=2000)
    supporting_characters: Optional[str] = Field(default=None, max_length=2000)
    world_description: Optional[str] = Field(default=None, max_length=2000)
    chapter_length: Optional[str] = Field(default="medium")  # short|medium|long
    user_id: Optional[int] = None

    @field_validator("genre")
    @classmethod
    def genre_allowed(cls, v: str) -> str:
        if v not in ALLOWED_GENRES:
            raise ValueError(f"genre must be one of: {', '.join(sorted(ALLOWED_GENRES))}")
        return v

    @field_validator("chapter_length")
    @classmethod
    def length_allowed(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if v not in {"short", "medium", "long"}:
            raise ValueError("chapter_length must be short, medium or long")
        return v


class StoryUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    theme: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    genre: Optional[str] = None
    tone: Optional[str] = None
    writing_style: Optional[str] = None
    status: Optional[str] = None
    overall_summary: Optional[str] = None

    @field_validator("status")
    @classmethod
    def status_allowed(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if v not in {"draft", "ongoing", "completed"}:
            raise ValueError("status must be draft, ongoing or completed")
        return v


class DecisionInput(BaseModel):
    selected_choice: Optional[str] = Field(default=None, max_length=500)
    branch_name: Optional[str] = Field(default=None, max_length=160)

    @field_validator("selected_choice")
    @classmethod
    def not_empty(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("selected_choice cannot be empty")
        return v


class CustomActionInput(BaseModel):
    custom_action: str = Field(min_length=3, max_length=1000)
    branch_name: Optional[str] = Field(default=None, max_length=160)


class BranchCreate(BaseModel):
    branch_name: str = Field(min_length=1, max_length=160)
    divergence_description: Optional[str] = Field(default=None, max_length=2000)


class BranchActivate(BaseModel):
    # body intentionally optional; activation uses the path branch_id
    pass


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------
class ChoiceOut(BaseModel):
    label: str
    description: Optional[str] = None
    consequence_hint: Optional[str] = None


class ChapterOut(BaseModel):
    id: int
    story_id: int
    branch_id: Optional[int] = None
    chapter_number: int
    title: str
    content: str
    summary: Optional[str] = None
    important_events: Optional[list] = None
    characters_present: Optional[list] = None
    unresolved_questions: Optional[list] = None
    continuity_notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class StoryOut(BaseModel):
    id: int
    title: str
    theme: str
    premise: Optional[str] = None
    genre: str
    tone: Optional[str] = None
    writing_style: Optional[str] = None
    protagonist_description: Optional[str] = None
    world_description: Optional[str] = None
    overall_summary: Optional[str] = None
    current_chapter_number: int
    current_branch_id: Optional[int] = None
    status: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CharacterOut(BaseModel):
    id: int
    name: str
    aliases: Optional[list] = None
    role: Optional[str] = None
    personality: Optional[str] = None
    appearance: Optional[str] = None
    background: Optional[str] = None
    goals: Optional[str] = None
    motivations: Optional[str] = None
    secrets: Optional[str] = None
    current_location: Optional[str] = None
    current_status: Optional[str] = None
    relationships_summary: Optional[str] = None
    knowledge_state: Optional[str] = None
    inventory: Optional[list] = None
    is_alive: bool = True
    first_appearance_chapter: int = 1
    last_appearance_chapter: int = 1

    class Config:
        from_attributes = True


class MemoryOut(BaseModel):
    id: int
    memory_type: str
    memory_text: str
    structured_data: Optional[dict] = None
    importance_score: float
    valid_from_chapter: int
    chapter_id: Optional[int] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class EventOut(BaseModel):
    id: int
    event_type: str
    description: str
    involved_characters: Optional[list] = None
    consequences: Optional[str] = None
    importance_score: float
    chapter_id: Optional[int] = None
    chronological_position: int = 0
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DecisionOut(BaseModel):
    id: int
    chapter_id: Optional[int] = None
    branch_id: Optional[int] = None
    selected_choice: Optional[str] = None
    custom_action: Optional[str] = None
    interpretation: Optional[str] = None
    consequences: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BranchOut(BaseModel):
    id: int
    branch_name: str
    parent_branch_id: Optional[int] = None
    divergence_description: Optional[str] = None
    branch_summary: Optional[str] = None
    is_active: bool = False
    chapter_count: int = 0
    created_at: Optional[datetime] = None


class PlotThreadOut(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    status: str
    importance_score: float
    clues: Optional[list] = None
    expected_payoff: Optional[str] = None
    introduced_chapter: int = 1

    class Config:
        from_attributes = True


class WorldStateOut(BaseModel):
    world_facts: Optional[list] = None
    locations: Optional[list] = None
    factions: Optional[list] = None
    current_conditions: Optional[str] = None
    active_conflicts: Optional[list] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RelationshipOut(BaseModel):
    id: int
    source_character_id: int
    target_character_id: int
    source_name: Optional[str] = None
    target_name: Optional[str] = None
    relationship_type: str
    relationship_strength: float
    relationship_history: Optional[str] = None


class GenerationStatus(BaseModel):
    generation_id: Optional[int] = None
    status: str
    validation_status: Optional[str] = None
    duration_ms: Optional[int] = None
    error: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
    database: str
    ai_provider: str
    ai_model: Optional[str] = None
    demo_mode: bool
    config_problems: list[str] = []


class AIHealthOut(BaseModel):
    ok: bool
    provider: str
    model: Optional[str] = None
    demo_mode: bool
    message: str
    setup_help: Optional[str] = None
