"""Database initialization, models and persistence tests."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import inspect as sa_inspect


def test_all_tables_created(test_db):
    inspector = sa_inspect(test_db.engine)
    tables = set(inspector.get_table_names())
    expected = {
        "users", "user_preferences", "stories", "story_branches", "characters",
        "character_relationships", "chapters", "story_events", "user_decisions",
        "story_memories", "world_states", "plot_threads", "narrative_plans",
        "story_generations",
    }
    missing = expected - tables
    assert not missing, f"Missing tables: {missing}"


def test_init_db_is_idempotent(test_db):
    from app.database import init_db

    init_db()
    init_db()  # second call must not raise or wipe data
    inspector = sa_inspect(test_db.engine)
    assert "stories" in inspector.get_table_names()


def test_additive_migration_preserves_data(test_db):
    """Simulate schema evolution: a LEGACY database (old schema + data) is opened
    by a newer backend version; init_db adds the missing columns and the data survives."""
    import tempfile
    from pathlib import Path

    import sqlalchemy as sa

    from app import database as db_mod

    original_url = str(db_mod.engine.url)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            legacy_url = f"sqlite:///{(Path(tmp) / 'legacy.db').as_posix()}"
            # Rebind WITHOUT init so we can craft a genuinely old schema
            db_mod.rebind_engine(legacy_url, run_init=False)
            with db_mod.engine.begin() as conn:
                conn.execute(sa.text("CREATE TABLE stories (id INTEGER PRIMARY KEY, title TEXT)"))
                conn.execute(sa.text("INSERT INTO stories (id, title) VALUES (1, 'Legacy Story')"))

            # The "upgrade": a new backend version starts and initializes the DB
            db_mod.init_db()

            with db_mod.engine.begin() as conn:
                cols = {row[1] for row in conn.execute(sa.text("PRAGMA table_info(stories)"))}
                row = conn.execute(sa.text("SELECT title FROM stories WHERE id=1")).fetchone()

            assert "overall_summary" in cols      # added by the additive migration
            assert "chapter_length" in cols       # added by the additive migration
            assert row[0] == "Legacy Story"       # data preserved
    finally:
        db_mod.rebind_engine(original_url)  # restore shared engine for other fixtures


def test_json_columns_roundtrip(test_db):
    from app.models import Chapter, Story

    from sqlalchemy.orm import Session

    with Session(test_db.engine) as session:
        story = Story(title="T", theme="theme here", genre="Fantasy")
        session.add(story)
        session.flush()
        ch = Chapter(
            story_id=story.id, chapter_number=1, title="C1", content="text",
            important_events=["a", "b"], choices=[{"label": "Go", "description": "", "consequence_hint": ""}],
        )
        session.add(ch)
        session.commit()
        session.expire_all()
        ch2 = session.get(Chapter, ch.id)
        assert ch2.important_events == ["a", "b"]
        assert ch2.choices[0]["label"] == "Go"
