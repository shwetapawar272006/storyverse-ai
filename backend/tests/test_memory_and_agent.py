"""Memory manager unit tests: recall, updates, relationships, continuity."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Character, Chapter, Story
from app.services.memory_manager import MemoryManager


def _make_story(session: Session) -> Story:
    story = Story(title="Memory Test", theme="testing memory", genre="Fantasy")
    session.add(story)
    session.commit()
    return story


def test_character_upsert_updates_instead_of_duplicates(test_db):
    with Session(test_db.engine) as session:
        story = _make_story(session)
        mm = MemoryManager(session, story)
        c1, created1 = mm.upsert_character({"name": "Elara", "role": "protagonist"}, 1)
        c2, created2 = mm.upsert_character({"name": "elara voss", "current_location": "Harbour"}, 2)
        assert created1 and not created2
        assert c1.id == c2.id
        assert c2.current_location == "Harbour"
        assert c2.last_appearance_chapter == 2


def test_episode_memory_recorded_and_retrieved(test_db):
    with Session(test_db.engine) as session:
        story = _make_story(session)
        mm = MemoryManager(session, story)
        chapter = Chapter(story_id=story.id, chapter_number=1, title="C1", content="x")
        session.add(chapter)
        session.flush()
        mm.record_event("The mentor vanished with the atlas", chapter_id=chapter.id,
                        importance_score=0.9, chapter_number=1)
        mm.add_memory("semantic", "The atlas was sworn destroyed.", importance_score=0.9)
        session.commit()

        mm2 = MemoryManager(session, story)
        context = mm2.build_memory_context(focus_text="mentor atlas vanished")
        assert "mentor" in context.lower() and "atlas" in context.lower()
        # critical memories survive retrieval ranking
        ranked = mm2.relevant_memories(focus_text="mentor atlas", limit=3)
        texts = " ".join(m.memory_text for m in ranked)
        assert "vanished" in texts and "destroyed" in texts


def test_relationship_upsert(test_db):
    with Session(test_db.engine) as session:
        story = _make_story(session)
        mm = MemoryManager(session, story)
        a, _ = mm.upsert_character({"name": "A"}, 1)
        b, _ = mm.upsert_character({"name": "B"}, 1)
        mm.upsert_relationship(a, b, "ally", 0.8, "childhood friends")
        mm.upsert_relationship(a, b, "rival", 0.6, "rivalry grew")
        from sqlalchemy import select

        from app.models import CharacterRelationship

        rels = list(session.execute(select(CharacterRelationship)).scalars().all())
        assert len(rels) == 1  # updated, not duplicated
        assert rels[0].relationship_type == "rival"


def test_world_state_merge(test_db):
    with Session(test_db.engine) as session:
        story = _make_story(session)
        mm = MemoryManager(session, story)
        mm.upsert_world_state({"world_facts": ["Magic is forbidden."], "locations": [{"name": "Archives"}]})
        mm.upsert_world_state({"world_facts": ["Magic is forbidden.", "The sea remembers."]})
        ws = mm.get_world_state()
        assert ws.world_facts.count("Magic is forbidden.") == 1
        assert "The sea remembers." in ws.world_facts


def test_continuity_checker_demo_passes(test_db):
    with Session(test_db.engine) as session:
        story = _make_story(session)
        mm = MemoryManager(session, story)
        facts = mm.established_facts_digest()
        from app.services.continuity_checker import ContinuityChecker

        checker = ContinuityChecker(session)
        result = checker.check(story, facts, "summary", "draft text", "do something")
        assert result.has_major_contradiction is False


def test_death_update(test_db):
    with Session(test_db.engine) as session:
        story = _make_story(session)
        mm = MemoryManager(session, story)
        char, _ = mm.upsert_character({"name": "Finch"}, 1)
        mm.update_character_fields({"name": "Finch", "is_alive": False}, 2)
        session.refresh(char)
        assert char.is_alive is False
        assert char.current_status == "deceased"
