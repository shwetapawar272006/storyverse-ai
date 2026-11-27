"""Application configuration loaded from environment variables / .env file."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

# Load backend/.env if present (backend runs with cwd=backend normally).
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env.local", override=False)


class ConfigError(Exception):
    """Raised when configuration is invalid or incomplete."""


class Settings:
    """Central settings object. All values are read from environment."""

    def __init__(self) -> None:
        # --- AI provider -------------------------------------------------
        # local (trained offline model) | openai | openai-compatible | demo
        self.AI_PROVIDER: str = os.getenv("AI_PROVIDER", "local").strip().lower()
        self.AI_API_KEY: str = os.getenv("AI_API_KEY", "").strip()
        self.AI_MODEL: str = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
        self.AI_BASE_URL: str = os.getenv("AI_BASE_URL", "").strip() or None
        self.AI_TEMPERATURE: float = float(os.getenv("AI_TEMPERATURE", "0.9"))
        self.AI_TIMEOUT_SECONDS: float = float(os.getenv("AI_TIMEOUT_SECONDS", "60"))
        self.AI_MAX_RETRIES: int = int(os.getenv("AI_MAX_RETRIES", "2"))

        # --- Database ----------------------------------------------------
        # Default to a predictable local SQLite file: backend/data/storyverse.db
        default_db = f"sqlite:///{(BACKEND_DIR / 'data' / 'storyverse.db').as_posix()}"
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", default_db)

        # --- App ----------------------------------------------------------
        self.CORS_ORIGINS: List[str] = [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "http://localhost:5174,http://127.0.0.1:5174").split(",")
            if o.strip()
        ]
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
        self.APP_NAME: str = "StoryVerse AI"
        self.APP_VERSION: str = "1.0.0"

        # --- Generation limits -------------------------------------------
        self.MAX_CHAPTER_WORDS: int = int(os.getenv("MAX_CHAPTER_WORDS", "700"))
        self.CONTINUITY_MAX_REVISIONS: int = 1  # bounded revision passes

    # ------------------------------------------------------------------
    @property
    def is_demo_provider(self) -> bool:
        return self.AI_PROVIDER in {"demo", "mock", ""}

    @property
    def is_openai_compatible(self) -> bool:
        return self.AI_PROVIDER in {"openai", "openai-compatible", "azure-openai"}

    def validate(self) -> List[str]:
        """Return a list of configuration problems (empty list = OK)."""
        problems: List[str] = []
        known = {"local", "openai", "openai-compatible", "azure-openai", "demo", "mock"}
        if self.AI_PROVIDER not in known:
            problems.append(
                f"AI_PROVIDER='{self.AI_PROVIDER}' is not recognised. "
                f"Use one of: {', '.join(sorted(known))}."
            )
        if self.AI_PROVIDER == "local":
            artifacts = BACKEND_DIR / "ml" / "artifacts"
            if not (artifacts / "narrative_ngram.json").exists():
                problems.append(
                    "Local model not trained yet. Run: python ml/download_datasets.py "
                    "&& python ml/train_markov.py && python ml/train_scorer.py"
                )
        if self.is_openai_compatible and not self.AI_API_KEY:
            problems.append(
                "AI_API_KEY is empty but AI_PROVIDER="
                f"'{self.AI_PROVIDER}' requires a key. Get one at "
                "https://platform.openai.com/api-keys and put it in backend/.env"
            )
        if not self.DATABASE_URL:
            problems.append("DATABASE_URL is empty.")
        return problems

    def as_dict(self) -> dict:
        return {
            "ai_provider": self.AI_PROVIDER,
            "ai_model": self.AI_MODEL if not self.is_demo_provider else "demo-model",
            "api_key_configured": bool(self.AI_API_KEY),
            "database_url": self.DATABASE_URL.split("///")[-1]
            if "sqlite" in self.DATABASE_URL
            else self.DATABASE_URL,
            "cors_origins": self.CORS_ORIGINS,
            "log_level": self.LOG_LEVEL,
        }


settings = Settings()
