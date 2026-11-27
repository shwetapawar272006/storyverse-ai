"""SQLAlchemy engine, session factory and automatic database initialization.

The SQLite database file is created automatically on backend startup.
Existing data is never deleted on restart: ``init_db`` only creates tables
that do not exist yet and runs a safe additive migration for new columns.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

logger = logging.getLogger("storyverse.database")


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def _ensure_sqlite_dir(url: str) -> None:
    """Create the parent directory of a sqlite file URL if needed."""
    if not url.startswith("sqlite"):
        return
    # sqlite:////abs/path or sqlite:///relative/path
    if url.startswith("sqlite:///"):
        path_part = url[len("sqlite:///"):]
        if path_part.startswith("/"):
            db_path = Path(path_part)
        else:  # relative to backend cwd
            db_path = Path.cwd() / path_part
        if str(db_path) not in {":memory:", ""}:
            db_path.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.DATABASE_URL)

engine: Engine = create_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
)

if settings.DATABASE_URL.startswith("sqlite"):

    @event.listens_for(Engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Transaction scope: commit on success, rollback on error."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Additive, non-destructive migration for SQLite dev databases
# ---------------------------------------------------------------------------

# If you add a column to a model after a dev DB already exists, register it
# here so startup adds the column with a safe default (data is preserved).
_ADDITIVE_COLUMNS: dict[str, list[tuple[str, str]]] = {
    # "table_name": [("column_name", "DDL type + default"), ...]
    "stories": [
        ("overall_summary", "TEXT DEFAULT ''"),
        ("current_branch_id", "INTEGER"),
        ("supporting_characters", "TEXT"),
        ("chapter_length", "VARCHAR(20) DEFAULT 'medium'"),
    ],
    "chapters": [
        ("choices", "TEXT"),
    ],
}


def _run_additive_migration() -> None:
    """Inspect existing tables and ADD missing columns. Never drops data."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, columns in _ADDITIVE_COLUMNS.items():
            if table not in existing_tables:
                continue  # table will be created by create_all anyway
            existing_cols = {c["name"] for c in inspector.get_columns(table)}
            for col_name, col_ddl in columns:
                if col_name not in existing_cols:
                    logger.info("Migration: adding column %s.%s", table, col_name)
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))


def init_db() -> None:
    """Create all tables if they do not exist. Safe to call on every start.

    - Creates the data directory automatically.
    - Never deletes or overwrites an existing database.
    - Runs additive migrations for newly added columns.
    """
    if settings.DATABASE_URL.startswith("sqlite"):
        _ensure_sqlite_dir(settings.DATABASE_URL)
    # Import models so they are registered on Base.metadata
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _run_additive_migration()
    logger.info("Database initialized at %s", settings.DATABASE_URL)


def rebind_engine(url: str, run_init: bool = True) -> None:
    """Point the app at a new database URL at runtime.

    Used by the test suite to simulate a backend restart: the old engine is
    disposed and a brand-new engine/sessionmaker is bound to the SAME file,
    exactly like a fresh uvicorn process reopening its SQLite database.
    """
    global engine, SessionLocal
    engine.dispose()
    is_sqlite = url.startswith("sqlite")
    if is_sqlite:
        _ensure_sqlite_dir(url)
    engine = create_engine(
        url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False} if is_sqlite else {},
    )
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    if run_init:
        init_db()


def reset_db() -> None:
    """DANGER: drop and recreate all tables. Only used by the test suite."""
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
