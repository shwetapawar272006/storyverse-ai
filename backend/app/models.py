"""SQLAlchemy ORM models for StoryVerse AI.

All models are created automatically via Base.metadata.create_all() at
startup (see app.database.init_db). JSON-ish fields use a JSON-encoded TEXT
column type so they work natively on SQLite.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------
class JSONText(TypeDecorator):
    """Store JSON-serializable structures as TEXT (SQLite compatible)."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect) -> Optional[str]:  # noqa: ANN001
        if value is None:
            return None
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False)

    def process_result_value(self, value: Optional[str], dialect) -> Any:  # noqa: ANN001
        if value is None or value == "":
            return None
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return value


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# User & preferences
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), default="Storyteller")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    stories: Mapped[list["Story"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    preferred_genres: Mapped[Optional[dict]] = mapped_column(JSONText, nullable=True)  # list[str]
    preferred_tone: Mapped[Optional[str]] = mapped_column(String(120))
    preferred_writing_style: Mapped[Optional[str]] = mapped_column(String(120))
    preferred_chapter_length: Mapped[Optional[str]] = mapped_column(String(60))  # short|medium|long
    content_preferences: Mapped[Optional[dict]] = mapped_column(JSONText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# ---------------------------------------------------------------------------
# Story
# ---------------------------------------------------------------------------
class Story(Base):
    __tablename__ = "stories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    theme: Mapped[str] = mapped_column(Text, nullable=False)
    premise: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    genre: Mapped[str] = mapped_column(String(60), default="Fantasy", index=True)
    tone: Mapped[Optional[str]] = mapped_column(String(120))
    writing_style: Mapped[Optional[str]] = mapped_column(String(120))
    protagonist_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    world_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    supporting_characters: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    chapter_length: Mapped[str] = mapped_column(String(20), default="medium")
    overall_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    current_chapter_number: Mapped[int] = mapped_column(Integer, default=0)
    current_branch_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)  # draft|ongoing|completed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[Optional[User]] = relationship(back_populates="stories")
    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="story", cascade="all, delete-orphan", order_by="Chapter.chapter_number"
    )
    characters: Mapped[list["Character"]] = relationship(back_populates="story", cascade="all, delete-orphan")
    events: Mapped[list["StoryEvent"]] = relationship(back_populates="story", cascade="all, delete-orphan")
    decisions: Mapped[list["UserDecision"]] = relationship(back_populates="story", cascade="all, delete-orphan")
    memories: Mapped[list["StoryMemory"]] = relationship(back_populates="story", cascade="all, delete-orphan")
    branches: Mapped[list["StoryBranch"]] = relationship(back_populates="story", cascade="all, delete-orphan")
    plot_threads: Mapped[list["PlotThread"]] = relationship(back_populates="story", cascade="all, delete-orphan")
    relationships: Mapped[list["CharacterRelationship"]] = relationship(
        back_populates="story", cascade="all, delete-orphan"
    )


class StoryBranch(Base):
    __tablename__ = "story_branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    parent_branch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("story_branches.id"), nullable=True)
    originating_chapter_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("chapters.id", use_alter=True, ondelete="SET NULL"), nullable=True
    )
    branch_name: Mapped[str] = mapped_column(String(160), nullable=False)
    divergence_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    branch_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    story: Mapped[Story] = relationship(back_populates="branches")
    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="branch", foreign_keys="Chapter.branch_id"
    )


# ---------------------------------------------------------------------------
# Characters & relationships
# ---------------------------------------------------------------------------
class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    aliases: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    role: Mapped[Optional[str]] = mapped_column(String(80))  # protagonist|ally|antagonist|neutral|unknown
    personality: Mapped[Optional[str]] = mapped_column(Text)
    appearance: Mapped[Optional[str]] = mapped_column(Text)
    background: Mapped[Optional[str]] = mapped_column(Text)
    goals: Mapped[Optional[str]] = mapped_column(Text)
    motivations: Mapped[Optional[str]] = mapped_column(Text)
    secrets: Mapped[Optional[str]] = mapped_column(Text)
    current_location: Mapped[Optional[str]] = mapped_column(String(200))
    current_status: Mapped[Optional[str]] = mapped_column(String(200))
    relationships_summary: Mapped[Optional[str]] = mapped_column(Text)
    knowledge_state: Mapped[Optional[str]] = mapped_column(Text)
    inventory: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    is_alive: Mapped[bool] = mapped_column(Boolean, default=True)
    first_appearance_chapter: Mapped[int] = mapped_column(Integer, default=1)
    last_appearance_chapter: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    story: Mapped[Story] = relationship(back_populates="characters")

    __table_args__ = (Index("ix_characters_story_name", "story_id", "name"),)


class CharacterRelationship(Base):
    __tablename__ = "character_relationships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    source_character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"), index=True)
    target_character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"), index=True)
    relationship_type: Mapped[str] = mapped_column(String(80), nullable=False)  # ally|rival|family|enemy|mentor...
    relationship_strength: Mapped[float] = mapped_column(Float, default=0.5)  # 0..1
    relationship_history: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    story: Mapped[Story] = relationship(back_populates="relationships")
    source: Mapped[Character] = relationship(foreign_keys=[source_character_id])
    target: Mapped[Character] = relationship(foreign_keys=[target_character_id])


# ---------------------------------------------------------------------------
# Chapters, events, decisions, memory
# ---------------------------------------------------------------------------
class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("story_branches.id"), nullable=True, index=True)
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    important_events: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    characters_present: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    unresolved_questions: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    choices: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [{label,description,consequence_hint}]
    continuity_notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    story: Mapped[Story] = relationship(back_populates="chapters")
    branch: Mapped[Optional[StoryBranch]] = relationship(
        back_populates="chapters", foreign_keys=[branch_id]
    )

    __table_args__ = (Index("ix_chapters_story_branch_num", "story_id", "branch_id", "chapter_number"),)


class StoryEvent(Base):
    __tablename__ = "story_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    chapter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True)
    branch_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(60), default="event")  # discovery|conflict|betrayal|death|decision...
    description: Mapped[str] = mapped_column(Text, nullable=False)
    involved_characters: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    consequences: Mapped[Optional[str]] = mapped_column(Text)
    importance_score: Mapped[float] = mapped_column(Float, default=0.5, index=True)  # 0..1
    chronological_position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    story: Mapped[Story] = relationship(back_populates="events")


class UserDecision(Base):
    __tablename__ = "user_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    chapter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True)
    branch_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    selected_choice: Mapped[Optional[str]] = mapped_column(Text)  # label of chosen choice
    custom_action: Mapped[Optional[str]] = mapped_column(Text)  # free text action
    interpretation: Mapped[Optional[str]] = mapped_column(Text)  # AI's reading of the action
    consequences: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    story: Mapped[Story] = relationship(back_populates="decisions")


class StoryMemory(Base):
    __tablename__ = "story_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    chapter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True)
    memory_type: Mapped[str] = mapped_column(String(30), index=True)  # working|episodic|semantic|narrative
    memory_text: Mapped[str] = mapped_column(Text, nullable=False)
    structured_data: Mapped[Optional[dict]] = mapped_column(JSONText, nullable=True)
    importance_score: Mapped[float] = mapped_column(Float, default=0.5, index=True)  # 0..1
    valid_from_chapter: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    story: Mapped[Story] = relationship(back_populates="memories")


# ---------------------------------------------------------------------------
# World state, plot threads, narrative plan
# ---------------------------------------------------------------------------
class WorldState(Base):
    __tablename__ = "world_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    world_facts: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    locations: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [{name, description}]
    factions: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)
    current_conditions: Mapped[Optional[str]] = mapped_column(Text)
    active_conflicts: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PlotThread(Base):
    __tablename__ = "plot_threads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="open", index=True)  # open|resolved|abandoned
    importance_score: Mapped[float] = mapped_column(Float, default=0.5)
    clues: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    expected_payoff: Mapped[Optional[str]] = mapped_column(Text)
    introduced_chapter: Mapped[int] = mapped_column(Integer, default=1)
    resolved_chapter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    story: Mapped[Story] = relationship(back_populates="plot_threads")


class NarrativePlan(Base):
    __tablename__ = "narrative_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    current_goal: Mapped[Optional[str]] = mapped_column(Text)
    upcoming_story_beats: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)  # [str]
    character_arcs: Mapped[Optional[str]] = mapped_column(Text)
    unresolved_conflicts: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)
    foreshadowing: Mapped[Optional[list]] = mapped_column(JSONText, nullable=True)
    pacing_notes: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class StoryGeneration(Base):
    """Audit log of every AI generation call (status, timing, validation)."""

    __tablename__ = "story_generations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    chapter_id: Mapped[Optional[int]] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(40), default="openai")
    model_name: Mapped[Optional[str]] = mapped_column(String(120))
    generation_status: Mapped[str] = mapped_column(String(30), default="pending")  # pending|success|failed
    generation_duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    validation_status: Mapped[Optional[str]] = mapped_column(String(30))  # passed|revised|conflict_reported
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# Convenience serializer used by API responses
def to_dict(obj: Any, exclude: Optional[set] = None) -> dict:
    """Serialize a model instance to a dict (JSON fields already decoded)."""
    exclude = exclude or set()
    out = {}
    for col in obj.__table__.columns:
        if col.name in exclude:
            continue
        value = getattr(obj, col.name)
        out[col.name] = value
    # decode JSON columns that came back as raw strings (defensive)
    for key, value in list(out.items()):
        if isinstance(value, str) and key in {
            "aliases", "inventory", "important_events", "characters_present",
            "unresolved_questions", "involved_characters", "structured_data",
            "world_facts", "locations", "factions", "active_conflicts",
            "clues", "upcoming_story_beats", "unresolved_conflicts",
            "foreshadowing", "preferred_genres", "content_preferences", "choices",
        }:
            try:
                out[key] = json.loads(value)
            except (TypeError, ValueError):
                pass
    return out
