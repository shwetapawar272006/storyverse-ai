
## 12. Local Trained Models & Realtime Delivery (v2)

StoryVerse AI now ships with its **own trained models**, so the app runs fully
offline with zero API keys:

| Artifact | Model | Training data | Use |
|---|---|---|---|
| `ml/artifacts/narrative_ngram.json` | Order-2 n-gram language model with order-1 backoff (pruned, sampled) | 8 public-domain novels (Project Gutenberg), ~4 MB of prose | Generates chapter prose, character-steered sentences |
| `ml/artifacts/genre_scorer.json` | Softmax (multinomial logistic) text classifier, NumPy vectorised, 4 000-token vocabulary | 200-word windows of the same corpus, labelled by source genre (8 classes) | Steers generation toward the requested genre; tags memories |

**Training pipeline** (`backend/ml/`): `download_datasets.py` (public-domain
corpus) → `preprocess.py` (Gutenberg boilerplate stripping, sentence/window
splitting) → `train_markov.py` (n-gram training + held-out perplexity) →
`train_scorer.py` (softmax training with train/val split and a sanity floor).
Metrics land in `ml/artifacts/model_manifest.json` and are exposed at
`GET /api/model/info`.

**Provider selection:** `AI_PROVIDER=local` (default) uses these trained
models through the same `generate_structured()` interface as the OpenAI
provider — the whole agent pipeline (interpret → plan → generate → continuity
check) is unchanged. `openai` / `openai-compatible` remain available for
higher-quality prose; `demo` remains the fixed labelled sample mode.

**Realtime streaming:** `WS /ws/stories/{story_id}` runs the canonical
`StoryAgent` pipeline in a worker thread and streams events to the browser:
`status` (memory → plan → writing) → `token` (chapter words in batches) →
`done` (chapter + choices + memory updates). The React reader consumes it via
`src/services/realtime.ts` and falls back to REST automatically if the socket
cannot connect. Docker Compose runs both services (`5174` ⇄ `8001`).
