# StoryVerse AI — AI-Based Interactive Storytelling Agent (v2: local trained models + realtime)

> **Your Imagination. Your Choices. Your Story.**

StoryVerse AI is an autonomous storytelling agent. You give it a theme; it writes a
living story chapter by chapter, **remembers every character, event and decision** in a
persistent memory system, and reshapes the narrative around your choices — including
alternate **branching timelines**, a **continuity checker**, TXT/PDF export, and
**realtime streaming** of chapters as they are written.

**v2 highlights**

- 🧠 **Own trained models, zero API keys required.** The app ships with an n-gram
  narrative language model and a softmax genre classifier **trained on your machine**
  from public-domain literature (Project Gutenberg). `AI_PROVIDER=local` is the default.
- ⚡ **Realtime delivery.** Chapters stream word-by-word over a WebSocket
  (`/ws/stories/{id}`) with live agent status (memory → plan → writing), plus automatic
  REST fallback.
- 🐍 **Python 3.14.x** runtime (tested on 3.14.8, managed with [uv](https://docs.astral.sh/uv/)).
- 🐳 **Docker Compose** for the whole stack, or plain VS Code terminals — both supported.

---

## 1. Requirements

| Tool | Version | Check |
|---|---|---|
| Python | **3.14.x** (3.11+ also works) | `python3 --version` |
| uv (recommended) or pip | latest | `uv --version` |
| Node.js | **18+ (20/22 recommended)** | `node --version` |

No paid APIs. No datasets to find by hand (the training script downloads public-domain
books). No manual table creation.

## 2. Folder Structure

```
StoryVerse-AI/
├── frontend/                     # React 18 + TypeScript + Vite + Tailwind (port 5174)
│   ├── src/
│   │   ├── components/           # Layout, ChoiceCard, StoryCard, Generating
│   │   ├── pages/                # Landing, CreateStory, StoryReader (realtime),
│   │   │                         # MemoryExplorer, Library, BranchExplorer
│   │   ├── services/api.ts       # typed REST client
│   │   ├── services/realtime.ts  # WebSocket streaming client + REST fallback
│   │   ├── hooks/  types/
│   │   └── App.tsx  main.tsx  index.css
│   ├── Dockerfile   vite.config.ts   # proxies /api and /ws → :8001
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI app, startup DB init, /api/model/info, WS router
│   │   ├── config.py  database.py  models.py  schemas.py
│   │   ├── api/                  # stories.py, memory.py, ws.py (realtime)
│   │   ├── services/             # story_agent (17-step pipeline), memory_manager,
│   │   │                         # ai_provider (local|openai|demo), local_provider
│   │   │                         # (trained model), story_generator, decision_analyzer,
│   │   │                         # narrative_planner, continuity_checker, export_service
│   │   └── prompts/story_prompts.py
│   ├── ml/                       # ★ training pipeline + artifacts
│   │   ├── download_datasets.py  # public-domain corpus (8 novels, ~4 MB)
│   │   ├── preprocess.py         # Gutenberg stripping, sentences, windows
│   │   ├── train_markov.py       # n-gram LM training + held-out perplexity
│   │   ├── train_scorer.py       # softmax genre classifier (NumPy)
│   │   └── artifacts/            # narrative_ngram.json (3.0 MB), genre_scorer.json
│   │                             # (177 KB), model_manifest.json (metrics)
│   ├── tests/                    # 28 pytest tests incl. realtime + trained-model checks
│   ├── Dockerfile  requirements.txt  .env.example  .gitignore
├── docker-compose.yml            # backend :8001 + frontend :5174, named volumes
├── README.md  ARCHITECTURE.md  ER_DIAGRAM.md  storyverse.code-workspace
```

## 3. Quick Start in VS Code (macOS)

1. `File ▸ Open Folder…` → select **StoryVerse-AI**; open the integrated terminal.

### Backend (Terminal 1, port 8001)

```bash
cd backend
pip install uv                       # once; or use python3.14 -m venv directly
uv venv --python 3.14 .venv
source .venv/bin/activate
uv pip install -p .venv/bin/python -r requirements.txt

# Train the local models (downloads ~4 MB of public-domain books, ~30 s total)
python ml/download_datasets.py
python ml/train_markov.py
python ml/train_scorer.py

cp .env.example .env                 # AI_PROVIDER=local works out of the box
uvicorn app.main:app --reload --port 8001
```

- API docs (Swagger): **http://localhost:8001/docs**
- Health: http://localhost:8001/api/health · AI status: `/api/health/ai`
- Trained-model provenance: **http://localhost:8001/api/model/info**

### Frontend (Terminal 2, port 5174)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5174** — Vite proxies `/api` and `/ws` to this project's
backend on :8001.

> **One-command alternative:** from the project root run `chmod +x start.sh && ./start.sh` —
> it creates the venv, trains the models if missing, starts the backend on :8001 and the
> frontend on :5174 in one terminal (Ctrl-C stops both).

### Demonstrate

1. **Create Your Story** → theme, genre, tone, style → the local trained model writes
   the opening chapter; characters/events are extracted into memory automatically.
2. Click a **choice** (or write a **custom action**) → the chapter streams in live
   (status → tokens → done), driven by the recorded decision and retrieved memories.
3. **Memory Explorer**: characters (with secrets/knowledge/inventory), relationships,
   timeline, the four memory stores, plot threads, world state.
4. **Branches**: create an alternate timeline; the original is preserved; switch freely.
5. **Restart the backend** → everything persists in `backend/data/storyverse.db`.
6. **Export** the story as TXT or PDF.

> Ports: **StoryVerse AI = 5174 / 8001** (AdCraft AI, the separate project, uses
> 5173 / 8000 — they can run side by side).

## 4. The Trained Models (all local, all offline)

Train with the three commands above (idempotent; artifacts are reused if present).

| Artifact | Model | Training data (public domain) | Measured (this build) |
|---|---|---|---|
| `narrative_ngram.json` (3.0 MB) | Order-2 n-gram LM + order-1 backoff, pruned (≥3 hits, top-6 continuations), weighted sampling | 8 Gutenberg novels (Alice, Frankenstein, Dracula, Sherlock, Treasure Island, Dorian Gray, Pride & Prejudice, The Time Machine) — 3.96 MB, 31,549 sentences | 36,866 bigram contexts · 13,145 unigram contexts · held-out perplexity proxy **141.4** on 36,333 tokens |
| `genre_scorer.json` (177 KB) | Softmax regression (multinomial logistic), NumPy-vectorised, 4,000-token BoW vocabulary, log1p + L2 features, 80 epochs | 6,832 labelled 200-word windows from the same books (8 genres) | train acc **0.627** · val acc **0.661** (10% hold-out) |
| `model_manifest.json` | provenance + hyper-parameters + metrics for both | — | served at `GET /api/model/info` |

The scorer steers generation (bounded reranking of sampled sentences toward the
requested genre) and tags memory; the n-gram model writes the prose, seeded from the
story's theme/action/characters. Both run through the same `generate_structured()`
interface as the hosted providers, so the agent pipeline is unchanged.

**Optional hosted upgrade:** set `AI_PROVIDER=openai`, `AI_API_KEY=sk-…`,
`AI_MODEL=gpt-4o-mini` in `backend/.env` and restart — same pipeline, stronger prose.
`demo` mode remains available with fixed, clearly-labelled sample narrative.

## 5. Realtime Streaming

- Endpoint: **`WS /ws/stories/{story_id}`** (Vite proxies `/ws` with `ws: true`).
- Client sends `{"selected_choice": "…"}` or `{"custom_action": "…"}`.
- Server streams: `status` (memory retrieval → interpretation/plan → writing) →
  `token` (chapter words in small batches) → `done` (chapter + choices + decision +
  continuity + generation metadata). Errors arrive as `{"type": "error"}`.
- The pipeline runs in a worker thread; the DB transaction semantics are identical to
  the REST routes. The React reader auto-falls back to REST if the socket fails.

## 6. API Overview

```
GET    /api/health                         GET  /api/health/ai
GET    /api/model/info                     ← training provenance
GET    /api/stories                        POST /api/stories
GET    /api/stories/{id}                   PATCH/DELETE /api/stories/{id}
POST   /api/stories/{id}/start             POST /api/stories/{id}/continue
POST   /api/stories/{id}/decisions         POST /api/stories/{id}/custom-action
POST   /api/stories/{id}/branches          GET  /api/stories/{id}/branches
POST   /api/stories/{id}/branches/{bid}/activate
GET    /api/stories/{id}/chapters|characters|memories|timeline|relationships|
                            plot-threads|world-state|decisions
GET    /api/stories/{id}/export?format=txt|pdf
WS     /ws/stories/{story_id}              ← realtime chapter streaming
```

## 7. Testing

```bash
cd backend && source .venv/bin/activate
python -m pytest -v
```

**29 tests**, all on Python 3.14, all offline: database init/migration, story CRUD +
validation, opening generation, character extraction, decisions, custom actions, memory
retrieval, world-state merge, relationships, continuity, branch isolation, exports,
restart persistence, **trained-artifact validation, local-provider generation, genre
scorer discrimination, real-protagonist naming, `/api/model/info`, and WebSocket
streaming incl. error paths**. No paid API calls anywhere.

## 8. Docker (optional)

```bash
docker compose up --build
```
Backend on :8001, frontend on :5174; the backend image trains the models on first run
if artifacts are missing; DB and artifacts live in named volumes.

## 9. Environment Configuration (`backend/.env`)

| Variable | Values | Purpose |
|---|---|---|
| `AI_PROVIDER` | `local` (default) · `openai` · `openai-compatible` · `demo` | Provider selection |
| `AI_API_KEY` | `sk-…` | Only for `openai*` — backend only, never frontend |
| `AI_MODEL` | `gpt-4o-mini` etc. | Hosted model name |
| `AI_BASE_URL` | optional | OpenAI-compatible endpoints |
| `DATABASE_URL` | `sqlite:///./data/storyverse.db` | Local persistent DB |
| `CORS_ORIGINS` | `http://localhost:5174,…` | Allowed frontend origins |
| `LOG_LEVEL` | `INFO` / `DEBUG` | Logging |

`.env` is git-ignored. Never commit real keys.

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| "Local model not trained yet" on startup | Run the three `python ml/…` commands from §3 |
| Training can't download books | Check network; re-run `python ml/download_datasets.py` (resumes) |
| Frontend: "Cannot reach the StoryVerse backend" | Backend must run on **8001**; check `lsof -i :8001` |
| Port 5174/8001 occupied | Change `port`/proxy target in `frontend/vite.config.ts` and the uvicorn `--port`; update `CORS_ORIGINS` |
| WebSocket stream fails / falls back to REST | Ensure backend runs (not only docs); corporate proxies may block WS — the app degrades gracefully |
| Python version errors | Use `uv venv --python 3.14` exactly as shown; requirements pin floors, not locks |
| Database reset by accident | Data lives in `backend/data/storyverse.db`; restarts never delete it |

## 11. Limitations

- The local n-gram model writes fluent but simple prose — it is a real trained model,
  not a hosted LLM; for publication-quality narrative switch to `AI_PROVIDER=openai`.
- The genre scorer is a bag-of-words classifier (~0.66 val accuracy on 8 classes).
- Single-user demo (no auth); SQLite; one active branch at a time; continuity checking
  is fact-based; memory retrieval is importance/recency/keyword scoring (no vectors).
- Training data is English public-domain literature; output is English.

## 12. Test & verification log (this build)

- Python **3.14.8** (uv-managed) · FastAPI 0.143 · SQLAlchemy 2.0 · NumPy 2.5.4 · pydantic 2.14
- Training runs: n-gram 2.2 s · scorer — both artifacts + manifest produced
- Backend suite: **28/28 passed** (incl. WebSocket + trained-model tests)
- Frontend production build: clean (`tsc -b && vite build`)
- Live dual-stack check: backend :8001 health/model-info/health-ai ✓ · WS round-trip ✓ ·
  story start → decision → memory-driven continuation ✓ · Vite :5174 proxy → :8001 ✓
- v2.1 polish: weighted sampling with repetition penalties, weak-opener filtering,
  end-of-sentence bias and real-protagonist naming (fixed the “an original” placeholder);
  re-run suite green
