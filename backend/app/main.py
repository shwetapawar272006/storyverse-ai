"""StoryVerse AI backend — FastAPI application entrypoint.

Running (from the backend/ directory):
    uvicorn app.main:app --reload --port 8000

On startup the SQLite database is created automatically (models, tables,
indexes). Existing data is never deleted.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import memory, stories, ws
from app.config import settings
from app.database import init_db

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("storyverse")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-Based Interactive Storytelling Agent. "
        "Create a story, make choices, and the agent remembers everything — "
        "characters, events, world state — and evolves the narrative accordingly."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    problems = settings.validate()
    if problems:
        for p in problems:
            logger.warning("Config: %s", p)
    init_db()
    logger.info(
        "StoryVerse AI ready (provider=%s, model=%s, demo_mode=%s)",
        settings.AI_PROVIDER,
        settings.AI_MODEL,
        settings.is_demo_provider,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": f"Internal error: {exc}"})


@app.get("/api/health", tags=["health"])
def health():
    """Liveness + configuration report."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": settings.DATABASE_URL.split("///")[-1] if "sqlite" in settings.DATABASE_URL else settings.DATABASE_URL,
        "ai_provider": settings.AI_PROVIDER,
        "ai_model": settings.AI_MODEL if not settings.is_demo_provider else "demo-model",
        "demo_mode": settings.is_demo_provider,
        "config_problems": settings.validate(),
    }


@app.get("/api/health/ai", tags=["health"])
def health_ai():
    """Detailed AI provider health with setup instructions when unconfigured."""
    problems = settings.validate()
    demo = settings.is_demo_provider
    if settings.AI_PROVIDER == "local":
        from app.services.local_provider import local_model_status

        status = local_model_status()
        if status["trained"]:
            return {
                "ok": True, "provider": "local", "model": "local-ngram-v1",
                "demo_mode": False,
                "message": (
                    "Using the locally TRAINED model (fully offline): an n-gram narrative "
                    "generator + genre scorer trained on public-domain literature. "
                    "No API key required. Set AI_PROVIDER=openai in backend/.env for "
                    "hosted-LLM quality."
                ),
                "setup_help": None,
            }
        return {
            "ok": False, "provider": "local", "model": None, "demo_mode": False,
            "message": "Local model not trained yet.",
            "setup_help": status["how_to_train"],
        }
    if demo:
        return {
            "ok": True,
            "provider": "demo",
            "model": "demo-model",
            "demo_mode": True,
            "message": (
                "Running in DEMONSTRATION MODE: chapters are clearly-labelled sample "
                "narrative, not live AI generation. Configure backend/.env with an API "
                "key for real AI storytelling."
            ),
            "setup_help": (
                "1) Get an API key at https://platform.openai.com/api-keys\n"
                "2) cp backend/.env.example backend/.env\n"
                "3) Set AI_PROVIDER=openai, AI_API_KEY=sk-..., AI_MODEL=gpt-4o-mini\n"
                "4) Restart the backend."
            ),
        }
    return {
        "ok": len(problems) == 0,
        "provider": settings.AI_PROVIDER,
        "model": settings.AI_MODEL,
        "demo_mode": False,
        "message": "AI provider configured." if not problems else "; ".join(problems),
        "setup_help": None if not problems else "Check backend/.env and restart the backend.",
    }


@app.get("/api/model/info", tags=["health"])
def model_info():
    """Training provenance and status of the bundled local models."""
    from app.services.local_provider import local_model_status

    return {"configured_provider": settings.AI_PROVIDER, "local_model": local_model_status()}


app.include_router(stories.router)
app.include_router(memory.router)
app.include_router(ws.router)
