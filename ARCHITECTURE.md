# StoryVerse AI — Architecture

## 1. Problem Statement

Build an **autonomous storytelling system**: a user provides a theme and an AI generates a
continuously evolving story. The agent must **remember previously introduced characters and
events** and **modify subsequent segments based on user decisions** — not just resend the
last paragraph.

## 2. Objectives

1. Real hosted-LLM generation (no datasets, no training, no local models).
2. Structured persistent memory (database, not chat history).
3. Decisions drive the plot through an explicit agent pipeline.
4. Continuity guarantees with bounded verification cost.
5. Branching timelines with isolated state.
6. Zero-infrastructure demo: `python venv + uvicorn`, `npm run dev`, SQLite.

## 3. High-Level Architecture

```
┌──────────────────────────── Browser ────────────────────────────┐
│  React + TS + Tailwind (Vite dev server :5174)                  │
│  Landing · Create · Reader · Memory Explorer · Library · Branch │
└──────────────┬──────────────────────────────────────────────────┘
               │ fetch /api/*  (Vite proxy → 127.0.0.1:8001; no keys in frontend)
┌──────────────▼──────────────────────────────────────────────────┐
│  FastAPI (uvicorn :8001)                                        │
│  api/stories.py  api/memory.py     schemas.py (validation)      │
└──────────────┬──────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────────┐
│  StoryAgent (services/story_agent.py) — the 17-step pipeline    │
│  ├─ DecisionAnalyzer   interpret the user's action              │
│  ├─ NarrativePlanner   plan next beats                          │
│  ├─ StoryGenerator     opening / continuation / revision        │
│  ├─ MemoryManager      read context · write extracted memory    │
│  └─ ContinuityChecker  validate draft (≤ 1 revision)            │
└──────────────┬──────────────────────────────────────────────────┘
               │                      │
┌──────────────▼───────────┐  ┌───────▼──────────────────────────┐
│  AIProvider abstraction  │  │  SQLAlchemy + SQLite             │
│  openai | compatible |   │  │  backend/data/storyverse.db      │
│  demo (labelled)         │  │  14 tables · created at startup  │
│  strict JSON-schema out  │  │  additive migration on boot      │
└──────────────────────────┘  └──────────────────────────────────┘
```

## 4. The Agent Workflow (per continuation)

| # | Step | Where |
|---|------|-------|
| 1–2 | Load story + active branch | `StoryAgent.continue_story` |
| 3 | Load latest chapter | `MemoryManager.latest_chapter` |
| 4 | Load characters | `Character` table |
| 5 | Retrieve relevant memories | `MemoryManager.relevant_memories` (importance × recency × keyword overlap) |
| 6 | Load past decisions | `UserDecision` |
| 7 | Read world state + open plot threads | `WorldState`, `PlotThread` |
| 8 | **Interpret** the user's action | `DecisionAnalyzer` → LLM |
| 9 | **Plan** the next chapter | `NarrativePlanner` → LLM |
| 10 | **Generate** the chapter | `StoryGenerator` → LLM (strict JSON schema) |
| 11 | Extract new characters + events | AI response → `upsert_character`, `record_event` |
| 12 | Update existing characters (location/status/knowledge/inventory/death) | `update_character_fields` |
| 13 | Update relationships + world state | `upsert_relationship`, `upsert_world_state` |
| 14 | Update plot threads + narrative memory | `_apply_thread_updates`, `add_memory` |
| 15 | **Continuity check** against established facts; ≤ 1 bounded revision | `ContinuityChecker` |
| 16 | Persist chapter + all memory writes **in one transaction** | `db.commit()` |
| 17 | Return chapter + choices; choices are persisted on the chapter row | API response |

Failures at step 8–15 raise `StoryGenerationError`; the route rolls back and returns
HTTP 502 with instructions — **existing chapters are never lost**, and the user can retry.

## 5. Memory Architecture

| Type | Content | Written when | Example |
|---|---|---|---|
| **Working** | Latest reader decision, current-scene anchors | every decision | `Reader's latest decision: Investigate his laboratory` |
| **Episodic** | Important events per chapter (importance ≥ 0.5) | every chapter | `[Ch.1] Elara brings the forbidden atlas to the reading table` |
| **Semantic** | Stable facts: characters, relationships, world rules | on extraction | `Character Finch (antagonist)…; knows: suspects Elara has the page` |
| **Narrative** | Rolling summary, chapter digests, foreshadowing, unresolved questions | every chapter | `Ch.3 "The Turn of the Brass Key": …` |

**Retrieval** (never “just the last chapter”): every candidate memory is scored by
`2·importance + 0.5·recency + 1.5·keyword-overlap(focus)`, memories with importance ≥ 0.85
are always retained (deaths, secrets, promises), and the prompt context is bounded
(rolling 6-chapter summary + top-k memories + full character/world/threads digest).

**Context-bounds strategy:** older chapters are represented by summaries in
`Story.overall_summary` (rolling, last 6) and narrative memories; full text is only
fetched for the immediately previous chapter.

## 6. Continuity Checker

Before a continuation is accepted, the drafted chapter + summary are compared (LLM,
temperature 0.1, ≤ 1 retry) against `established_facts_digest()`: every character's
alive/status/location/knowledge/inventory, world rules, open plot threads, high-importance
past events, and the reader's latest decision.

- **Major contradiction** → exactly **one** bounded revision request, then re-accept; result
  (`passed | revised | conflict_reported`) is stored on the chapter (`continuity_notes`)
  and in `StoryGeneration.validation_status`.
- Minor stylistic differences are **not** flagged, and a failed check never blocks saving.

## 7. Branching

`StoryBranch` rows form a tree (`parent_branch_id`, `originating_chapter_id`). Chapter 1
and pre-branch chapters are shared (queried by `branch_id IN (active, NULL)`); new
chapters, decisions, events, world state and plot threads attach to the branch id.
Switching a branch flips `is_active` + `story.current_branch_id` — the original timeline
is never overwritten.

## 8. Database & Data Safety

- `init_db()` runs at startup: `mkdir data/` → `Base.metadata.create_all()` → additive
  `ALTER TABLE … ADD COLUMN` migration registered in `_ADDITIVE_COLUMNS` (data preserved;
  no manual SQL, no silent drops).
- Every continuation persists chapter + events + memories + character/world/thread
  updates in **one transaction**; `PRAGMA foreign_keys=ON`, WAL journal.
- Restarting the backend never deletes data (`create_all` is idempotent); proven by test.

## 9. AI Provider Abstraction

`ai_provider.py` exposes one interface — `generate_structured(system, user, response_model)`
returning validated pydantic objects:

| Provider | Config | Behaviour |
|---|---|---|
| **OpenAI** | `AI_PROVIDER=openai` | Official SDK; strict JSON-schema response format; graceful fallback to plain JSON extraction; bounded retries; typed error translation (auth/quota/timeout/network) |
| **OpenAI-compatible** | `openai-compatible` + `AI_BASE_URL` | Same client against any compatible endpoint |
| **Demo** | `demo` | Deterministic labelled sample payloads; used by the whole test suite; never presented as live AI |

Every structured response (`OpeningGeneration`, `ContinueGeneration`, `DecisionInterpretation`,
`NarrativePlanOut`, `ContinuityCheckOut`) is a strict JSON schema compiled from pydantic
models — invalid model output is retried, then surfaced as a clean error.

## 10. Frontend

Six routed pages (`react-router-dom`), Lucide icons, editorial “premium storytelling”
aesthetic (Fraunces/Source Serif 4, ink/gold palette, drop caps, ambient gradients).
`services/api.ts` is the single typed client (relative `/api` via the Vite proxy —
**no keys, no absolute URLs**). Loading states (AI-writing panel), error states with
retry + setup help, confirmation dialogs, and a labelled demo banner are all implemented;
every visible button performs a real action.

## 11. Security Notes

API keys live only in `backend/.env` (git-ignored) and are read exclusively by the
backend process; the frontend never sees provider configuration. AI output is parsed as
data (strict schemas) and never treated as instructions to the application; user input is
validated by pydantic; parameter-free SQLAlchemy ORM queries prevent SQL injection.
