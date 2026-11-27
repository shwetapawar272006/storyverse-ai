#!/usr/bin/env bash
# StoryVerse AI — one-command dev launcher (backend :8001 + frontend :5174).
# Creates the venv, trains the local models if missing, then starts both.
set -euo pipefail
cd "$(dirname "$0")"

# 1. backend venv (Python 3.14 via uv; falls back to system python3)
cd backend
if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.14 .venv
    uv pip install -p .venv/bin/python -r requirements.txt
  else
    python3 -m venv .venv
    .venv/bin/pip install --quiet -r requirements.txt
  fi
fi

# 2. train the local models if artifacts are missing (public-domain corpus)
if [ ! -f ml/artifacts/narrative_ngram.json ]; then
  .venv/bin/python ml/download_datasets.py
  .venv/bin/python ml/train_markov.py
  .venv/bin/python ml/train_scorer.py
fi

# 3. start the backend on :8001
.venv/bin/uvicorn app.main:app --port 8001 > ../backend.log 2>&1 &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT
echo "backend: http://localhost:8001/docs  (log: backend.log)"

# 4. start the frontend on :5174 (this foreground process; Ctrl-C stops both)
cd ../frontend
[ -d node_modules ] || npm install --no-audit --no-fund
npm run dev -- --port 5174 --strictPort
