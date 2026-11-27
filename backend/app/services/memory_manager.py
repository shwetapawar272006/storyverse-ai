"""Persistent memory system for the storytelling agent.

Four memory types (stored in story_memories):
  - working   : what the current scene needs (last chapter summary, last decision)
  - episodic  : important events from previous chapters
  - semantic  : stable facts — characters, relationships, locations, world rules
  - narrative : overall summary, arcs, promises, clues, mysteries, conflicts

Retrieval is importance-based + recency + keyword relevance, executed with
plain SQLAlchemy queries over SQLite (no vector store required).
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    Chapter,
    Character,
    CharacterRelationship,
    PlotThread,
    Story,
    StoryBranch,
    StoryEvent,
    StoryMemory,
    UserDecision,
    WorldState,
)

logger = logging.getLogger("storyverse.memory")

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "from", "by", "is", "was", "were", "are", "be", "been", "her", "his",
    "she", "he", "they", "them", "their", "its", "it", "as", "that", "this",
    "into", "about", "after", "before", "while", "when", "what", "which", "who",
    "him", "you", "your", "i", "we", "not", "no", "do", "did", "does", "will",
}


def _keywords(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-zA-Z']{3,}", (text or "").lower()) if w not in STOPWORDS]


class MemoryManager:
    """Reads and writes the story's persistent memory, scoped to a branch."""

    def __init__(self, db: Session, story: Story, branch_id: Optional[int] = None):
        self.db = db
        self.story = story
        self.branch_id = branch_id if branch_id is not None else story.current_branch_id

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------
    def add_memory(
        self,
        memory_type: str,
        memory_text: str,
        *,
        chapter_id: Optional[int] = None,
        structured_data: Optional[dict] = None,
        importance_score: float = 0.5,
        valid_from_chapter: int = 1,
    ) -> StoryMemory:
        mem = StoryMemory(
            story_id=self.story.id,
            chapter_id=chapter_id,
            memory_type=memory_type,
            memory_text=memory_text,
            structured_data=structured_data,
            importance_score=max(0.0, min(1.0, importance_score)),
            valid_from_chapter=valid_from_chapter,
        )
        self.db.add(mem)
        self.db.flush()
        return mem

    def record_event(
        self,
        description: str,
        *,
        chapter_id: Optional[int] = None,
        event_type: str = "event",
        involved_characters: Optional[List[str]] = None,
        consequences: str = "",
        importance_score: float = 0.5,
        chapter_number: int = 0,
    ) -> StoryEvent:
        evt = StoryEvent(
            story_id=self.story.id,
            chapter_id=chapter_id,
            branch_id=self.branch_id,
            event_type=event_type,
            description=description,
            involved_characters=involved_characters or [],
            consequences=consequences or None,
            importance_score=max(0.0, min(1.0, importance_score)),
            chronological_position=chapter_number,
        )
        self.db.add(evt)
        self.db.flush()
        # Mirror important events into episodic memory
        if importance_score >= 0.5:
            self.add_memory(
                "episodic",
                f"[Ch.{chapter_number}] {description}",
                chapter_id=chapter_id,
                structured_data={"event_type": event_type, "characters": involved_characters or []},
                importance_score=importance_score,
                valid_from_chapter=chapter_number,
            )
        return evt

    def record_decision(
        self,
        *,
        chapter_id: Optional[int] = None,
        selected_choice: Optional[str] = None,
        custom_action: Optional[str] = None,
        interpretation: str = "",
        consequences: str = "",
    ) -> UserDecision:
        decision = UserDecision(
            story_id=self.story.id,
            chapter_id=chapter_id,
            branch_id=self.branch_id,
            selected_choice=selected_choice,
            custom_action=custom_action,
            interpretation=interpretation or None,
            consequences=consequences or None,
        )
        self.db.add(decision)
        self.db.flush()
        # Decisions are high-importance working+narrative memories
        text = custom_action or selected_choice or ""
        self.add_memory(
            "working",
            f"Reader's latest decision: {text}",
            chapter_id=chapter_id,
            structured_data={"selected_choice": selected_choice, "custom_action": custom_action},
            importance_score=0.95,
            valid_from_chapter=self.story.current_chapter_number,
        )
        return decision

    def upsert_world_state(self, world_payload: Dict[str, Any]) -> WorldState:
        ws = (
            self.db.execute(
                select(WorldState).where(
                    WorldState.story_id == self.story.id, WorldState.branch_id == self.branch_id
                )
            ).scalar_one_or_none()
        )
        if ws is None:
            ws = WorldState(story_id=self.story.id, branch_id=self.branch_id)
            self.db.add(ws)
        for field_name in ("world_facts", "locations", "factions", "current_conditions", "active_conflicts"):
            value = world_payload.get(field_name)
            if value in (None, "", [], {}):
                continue
            if field_name == "world_facts":
                existing = ws.world_facts or []
                merged = existing + [f for f in value if f not in existing]
                ws.world_facts = merged[-30:]  # bound the list
            elif field_name == "locations":
                existing_names = {loc.get("name") for loc in (ws.locations or [])}
                new = [loc for loc in value if loc.get("name") not in existing_names]
                ws.locations = (ws.locations or []) + new
            elif field_name == "factions":
                existing = ws.factions or []
                ws.factions = (existing + [f for f in value if f not in existing])[-20:]
            elif field_name == "active_conflicts":
                existing = ws.active_conflicts or []
                ws.active_conflicts = (existing + [f for f in value if f not in existing])[-15:]
            else:  # current_conditions
                ws.current_conditions = value
        self.db.flush()
        return ws

    # ------------------------------------------------------------------
    # Character helpers
    # ------------------------------------------------------------------
    def find_character(self, name: str) -> Optional[Character]:
        """Resolve a character by name, alias, or word-boundary fuzzy match.

        Handles the model returning 'Alistair Finch' for 'Professor Alistair Finch'
        or 'Elara' for 'Elara Voss' — updates the existing row, never duplicates.
        """
        name_clean = (name or "").strip().lower()
        if not name_clean:
            return None
        chars = self.db.execute(select(Character).where(Character.story_id == self.story.id)).scalars().all()

        def names_of(c: Character) -> List[str]:
            return [c.name.lower()] + [(a or "").lower() for a in (c.aliases or []) if a]

        # 1. exact match on name or alias
        for c in chars:
            if name_clean in names_of(c):
                return c
        # 2. word-boundary containment (either direction)
        for c in chars:
            for cand in names_of(c):
                if not cand:
                    continue
                if re.search(rf"\b{re.escape(cand)}\b", name_clean) or re.search(
                    rf"\b{re.escape(name_clean)}\b", cand
                ):
                    return c
        return None

    def upsert_character(self, payload: Dict[str, Any], chapter_number: int) -> Tuple[Character, bool]:
        """Create or update a character. Returns (character, created)."""
        existing = self.find_character(payload.get("name", ""))
        if existing is not None:
            created = False
            for field_name in ("role", "personality", "appearance", "background", "goals",
                               "motivations", "secrets", "knowledge_state"):
                value = payload.get(field_name)
                if value and not getattr(existing, field_name):
                    setattr(existing, field_name, value)
            if payload.get("current_location"):
                existing.current_location = payload["current_location"]
            if payload.get("current_status"):
                existing.current_status = payload["current_status"]
            inv = payload.get("inventory") or []
            if inv:
                merged = list(existing.inventory or [])
                for item in inv:
                    if item and item not in merged:
                        merged.append(item)
                existing.inventory = merged
            existing.is_alive = bool(payload.get("is_alive", existing.is_alive))
            existing.last_appearance_chapter = max(existing.last_appearance_chapter, chapter_number)
            return existing, created

        char = Character(
            story_id=self.story.id,
            name=payload.get("name", "Unknown"),
            aliases=payload.get("aliases") or [],
            role=payload.get("role") or "unknown",
            personality=payload.get("personality") or None,
            appearance=payload.get("appearance") or None,
            background=payload.get("background") or None,
            goals=payload.get("goals") or None,
            motivations=payload.get("motivations") or None,
            secrets=payload.get("secrets") or None,
            current_location=payload.get("current_location") or None,
            current_status=payload.get("current_status") or None,
            knowledge_state=payload.get("knowledge_state") or None,
            inventory=payload.get("inventory") or [],
            is_alive=bool(payload.get("is_alive", True)),
            first_appearance_chapter=chapter_number,
            last_appearance_chapter=chapter_number,
        )
        self.db.add(char)
        self.db.flush()
        # Semantic memory for the new character
        self.add_memory(
            "semantic",
            f"Character {char.name} ({char.role or 'unknown'}) first appears in chapter {chapter_number}. "
            f"{(char.personality or '')[:200]}".strip(),
            chapter_id=None,
            structured_data={"character_id": char.id, "name": char.name},
            importance_score=0.8 if char.role == "protagonist" else 0.6,
            valid_from_chapter=chapter_number,
        )
        return char, True

    def update_character_fields(self, update: Dict[str, Any], chapter_number: int) -> Optional[Character]:
        char = self.find_character(update.get("name", ""))
        if char is None:
            return None
        if update.get("current_location"):
            char.current_location = update["current_location"]
        if update.get("current_status"):
            char.current_status = update["current_status"]
        if update.get("knowledge_state"):
            char.knowledge_state = update["knowledge_state"]
        if update.get("is_alive") is not None:
            char.is_alive = bool(update["is_alive"])
            if not char.is_alive:
                char.current_status = "deceased"
        additions = update.get("inventory_add") or []
        if additions:
            merged = list(char.inventory or [])
            for item in additions:
                if item and item not in merged:
                    merged.append(item)
            char.inventory = merged
        if update.get("personality_add"):
            sep = " " if char.personality else ""
            char.personality = (char.personality or "") + sep + update["personality_add"]
        char.last_appearance_chapter = max(char.last_appearance_chapter, chapter_number)
        self.db.flush()
        return char

    def upsert_relationship(
        self, source: Character, target: Character, rel_type: str, strength: float, history: str
    ) -> CharacterRelationship:
        rel = (
            self.db.execute(
                select(CharacterRelationship).where(
                    CharacterRelationship.story_id == self.story.id,
                    CharacterRelationship.source_character_id == source.id,
                    CharacterRelationship.target_character_id == target.id,
                )
            ).scalar_one_or_none()
        )
        if rel is None:
            rel = CharacterRelationship(
                story_id=self.story.id,
                source_character_id=source.id,
                target_character_id=target.id,
            )
            self.db.add(rel)
        rel.relationship_type = rel_type or rel.relationship_type
        rel.relationship_strength = max(0.0, min(1.0, strength if strength is not None else 0.5))
        if history:
            rel.relationship_history = history
        self.db.flush()
        return rel

    # ------------------------------------------------------------------
    # Reads / context assembly
    # ------------------------------------------------------------------
    def active_branch(self) -> Optional[StoryBranch]:
        if self.branch_id is None:
            return None
        return self.db.get(StoryBranch, self.branch_id)

    def branch_chain_ids(self) -> List[int]:
        """IDs of the active branch and all its ancestors (trunk included)."""
        ids: List[int] = []
        seen: set = set()
        current = self.active_branch()
        while current is not None and current.id not in seen:
            seen.add(current.id)
            ids.append(current.id)
            if current.parent_branch_id:
                current = self.db.get(StoryBranch, current.parent_branch_id)
            else:
                break
        return ids

    def branch_chapters(self) -> List[Chapter]:
        """Chapters visible from the active branch: its own + ancestors' + shared."""
        stmt = select(Chapter).where(Chapter.story_id == self.story.id)
        if self.branch_id is not None:
            chain = self.branch_chain_ids()
            stmt = stmt.where(or_(Chapter.branch_id.in_(chain), Chapter.branch_id.is_(None)))
        stmt = stmt.order_by(Chapter.chapter_number)
        return list(self.db.execute(stmt).scalars().all())

    def latest_chapter(self) -> Optional[Chapter]:
        chapters = self.branch_chapters()
        return chapters[-1] if chapters else None

    def get_world_state(self) -> Optional[WorldState]:
        return self.db.execute(
            select(WorldState).where(
                WorldState.story_id == self.story.id, WorldState.branch_id == self.branch_id
            )
        ).scalar_one_or_none()

    def open_plot_threads(self) -> List[PlotThread]:
        stmt = select(PlotThread).where(
            PlotThread.story_id == self.story.id,
            PlotThread.status == "open",
            (PlotThread.branch_id == self.branch_id) | (PlotThread.branch_id.is_(None)),
        ).order_by(PlotThread.importance_score.desc())
        return list(self.db.execute(stmt).scalars().all())

    def relevant_memories(self, focus_text: str = "", limit: int = 25) -> List[StoryMemory]:
        """Importance + recency + keyword-relevance retrieval."""
        stmt = select(StoryMemory).where(
            StoryMemory.story_id == self.story.id,
            StoryMemory.valid_from_chapter <= max(1, self.story.current_chapter_number + 1),
        )
        memories = list(self.db.execute(stmt).scalars().all())
        if not memories:
            return []
        focus_words = set(_keywords(focus_text))
        max_chapter = max((m.valid_from_chapter for m in memories), default=1) or 1

        def score(m: StoryMemory) -> float:
            s = m.importance_score * 2.0
            s += (m.valid_from_chapter / max_chapter) * 0.5  # recency bias
            if focus_words:
                words = set(_keywords(m.memory_text))
                overlap = len(words & focus_words)
                if overlap:
                    s += min(1.0, overlap / max(1, len(focus_words))) * 1.5
            # Never lose high-importance facts (deaths, secrets, promises)
            if m.importance_score >= 0.85:
                s += 0.6
            return s

        ranked = sorted(memories, key=score, reverse=True)
        keep = ranked[:limit]
        # Always retain critical semantic facts even when many chapters pass
        critical = [m for m in memories if m.importance_score >= 0.85 and m not in keep]
        return keep + critical[:10]

    def build_memory_context(self, focus_text: str = "") -> str:
        """Assemble the full memory prompt for the LLM (bounded)."""
        parts: List[str] = []

        # 1. Story-level narrative memory
        if self.story.overall_summary:
            parts.append("STORY SO FAR:\n" + self.story.overall_summary)

        # 2. Working memory: last chapter + last decision
        last = self.latest_chapter()
        if last is not None:
            parts.append(
                f"PREVIOUS CHAPTER (Ch.{last.chapter_number} \"{last.title}\") summary:\n{last.summary or ''}"
            )

        # 3. Branch info
        branch = self.active_branch()
        if branch is not None and branch.parent_branch_id is not None:
            parts.append(
                f"ACTIVE BRANCH: \"{branch.branch_name}\" — {branch.divergence_description or ''} "
                "(an alternate timeline; earlier main-branch facts still apply unless this branch changed them)"
            )

        # 4. Semantic memory: characters
        chars = self.db.execute(
            select(Character).where(Character.story_id == self.story.id).order_by(Character.last_appearance_chapter.desc())
        ).scalars().all()
        if chars:
            lines = []
            for c in chars[:12]:
                status = "deceased" if not c.is_alive else (c.current_status or "status unknown")
                lines.append(
                    f"- {c.name} ({c.role or 'unknown'}, alive={c.is_alive}) — {status}; "
                    f"location: {c.current_location or 'unknown'}; "
                    f"knowledge: {(c.knowledge_state or 'n/a')[:150]}; "
                    f"inventory: {', '.join(c.inventory or []) or 'none'}"
                )
            parts.append("KNOWN CHARACTERS:\n" + "\n".join(lines))

        # 5. Relationships
        rels = self.db.execute(
            select(CharacterRelationship).where(CharacterRelationship.story_id == self.story.id)
        ).scalars().all()
        if rels:
            id_map = {c.id: c.name for c in chars}
            lines = [
                f"- {id_map.get(r.source_character_id, '?')} -> {id_map.get(r.target_character_id, '?')}: "
                f"{r.relationship_type} (strength {r.relationship_strength:.1f})"
                for r in rels[:15]
            ]
            parts.append("RELATIONSHIPS:\n" + "\n".join(lines))

        # 6. World state
        ws = self.get_world_state()
        if ws is not None:
            lines = []
            if ws.world_facts:
                lines.append("World facts: " + "; ".join(ws.world_facts[-8:]))
            if ws.current_conditions:
                lines.append("Current conditions: " + ws.current_conditions)
            if ws.active_conflicts:
                lines.append("Active conflicts: " + "; ".join(ws.active_conflicts[-5:]))
            if lines:
                parts.append("WORLD STATE:\n" + "\n".join(lines))

        # 7. Episodic + narrative memories (retrieved, not all)
        memories = self.relevant_memories(focus_text=focus_text, limit=20)
        if memories:
            lines = [
                f"[{m.memory_type}|ch{m.valid_from_chapter}|importance {m.importance_score:.1f}] {m.memory_text[:250]}"
                for m in memories
            ]
            parts.append("RETRIEVED MEMORIES (episodic/narrative):\n" + "\n".join(lines))

        # 8. Open plot threads
        threads = self.open_plot_threads()
        if threads:
            lines = [
                f"- {t.title}: {t.description or ''} (since ch.{t.introduced_chapter}, importance {t.importance_score:.1f})"
                for t in threads[:8]
            ]
            parts.append("OPEN PLOT THREADS:\n" + "\n".join(lines))

        # 9. Recent decisions
        stmt = select(UserDecision).where(UserDecision.story_id == self.story.id).order_by(UserDecision.id.desc()).limit(5)
        decisions = list(self.db.execute(stmt).scalars().all())
        if decisions:
            lines = [
                f"- Ch.{'?'}: chose \"{(d.selected_choice or d.custom_action or '')[:120]}\""
                for d in reversed(decisions)
            ]
            parts.append("RECENT READER DECISIONS:\n" + "\n".join(lines))

        return "\n\n".join(parts) if parts else "This is the beginning of the story."

    def established_facts_digest(self) -> str:
        """Compact, hard facts for the continuity checker."""
        lines: List[str] = []
        for c in self.db.execute(select(Character).where(Character.story_id == self.story.id)).scalars().all():
            state = "DECEASED" if not c.is_alive else (c.current_status or "alive")
            lines.append(
                f"CHARACTER {c.name}: {state}; at {c.current_location or 'unknown'}; "
                f"knows: {(c.knowledge_state or 'n/a')[:120]}; carries: {', '.join(c.inventory or []) or 'nothing'}"
            )
        ws = self.get_world_state()
        if ws is not None and ws.world_facts:
            lines.append("WORLD RULES: " + " | ".join(ws.world_facts[-8:]))
        threads = self.open_plot_threads()
        for t in threads[:6]:
            lines.append(f"PLOT THREAD: {t.title} — {t.description or ''}")
        last = self.latest_chapter()
        if last is not None:
            lines.append(f"LAST CHAPTER (Ch.{last.chapter_number}) ended with: {(last.summary or '')[:300]}")
        events = self.db.execute(
            select(StoryEvent).where(
                StoryEvent.story_id == self.story.id, StoryEvent.importance_score >= 0.7
            ).order_by(StoryEvent.id.desc()).limit(10)
        ).scalars().all()
        for e in reversed(events):
            lines.append(f"KEY EVENT (ch.{e.chronological_position}): {e.description[:200]}")
        return "\n".join(lines) if lines else "No established facts yet."
