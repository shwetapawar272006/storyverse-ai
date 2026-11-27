"""Train the genre scorer: softmax (multinomial logistic) regression in NumPy.

Features: bag-of-words counts over fixed 200-word windows of the training
books (public domain) -> probabilities over the 8 supported genres. Used by
the local provider to steer prose toward the requested genre and by the
Memory Explorer to tag memories.

Usage:  python ml/train_scorer.py
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from download_datasets import BOOKS  # noqa: E402
from preprocess import load_book, windows  # noqa: E402

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
VOCAB_SIZE = 4000
EPOCHS = 80
LR = 2.0
SEED = 7
MIN_ACC = 0.55  # sanity floor for a bag-of-words model on 8 classes


def build_features() -> tuple[list[tuple[dict[str, int], str]], list[str]]:
    data: list[tuple[dict[str, int], str]] = []
    for fname, (_url, genre) in BOOKS.items():
        text = load_book(RAW / fname)
        for win in windows(text):
            counts: dict[str, int] = {}
            for tok in re.findall(r"[a-zA-Z']+", win.lower()):
                counts[tok] = counts.get(tok, 0) + 1
            data.append((counts, genre))
    return data, sorted({g for _, g in data})


def main() -> None:
    t0 = time.time()
    data, labels = build_features()
    rng = np.random.default_rng(SEED)
    order = rng.permutation(len(data))
    data = [data[i] for i in order]

    df: dict[str, int] = {}
    for counts, _ in data:
        for w in counts:
            df[w] = df.get(w, 0) + 1
    vocab = [w for w, _ in sorted(df.items(), key=lambda kv: (-kv[1], kv[0]))[:VOCAB_SIZE]]
    vindex = {w: i for i, w in enumerate(vocab)}
    labels_sorted = labels
    lindex = {g: i for i, g in enumerate(labels_sorted)}
    n_classes = len(labels_sorted)

    n = len(data)
    X = np.zeros((n, len(vocab)), dtype=np.float32)
    y = np.zeros(n, dtype=np.int64)
    for row, (counts, genre) in enumerate(data):
        for w, c in counts.items():
            j = vindex.get(w)
            if j is not None:
                X[row, j] = math.log1p(c)
        y[row] = lindex[genre]
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    X /= norms

    split = int(n * 0.9)
    Xtr, ytr = X[:split], y[:split]
    Xva, yva = X[split:], y[split:]
    Ytr = np.eye(n_classes, dtype=np.float32)[ytr]

    W = np.zeros((len(vocab), n_classes), dtype=np.float32)
    b = np.zeros(n_classes, dtype=np.float32)

    def accuracy(Xs: np.ndarray, ys: np.ndarray) -> float:
        scores = Xs @ W + b
        return float((scores.argmax(axis=1) == ys).mean())

    for _epoch in range(EPOCHS):
        scores = Xtr @ W + b
        scores -= scores.max(axis=1, keepdims=True)
        probs = np.exp(scores)
        probs /= probs.sum(axis=1, keepdims=True)
        grad = Xtr.T @ (probs - Ytr) / len(Xtr)
        W -= LR * grad.astype(np.float32)
        b -= LR * (probs - Ytr).mean(axis=0).astype(np.float32)

    val_acc = accuracy(Xva, yva)
    train_acc = accuracy(Xtr, ytr)
    if val_acc < MIN_ACC:
        raise SystemExit(f"Validation accuracy {val_acc:.2f} below floor {MIN_ACC} — refusing to save a broken model.")

    # Compact storage: rounded weights, drop near-zero entries.
    weights: list[list[list[float]]] = []
    Wnp = W.numpy() if hasattr(W, "numpy") else W
    for i in range(len(vocab)):
        row = [
            [round(float(Wnp[i, k]), 4), k]
            for k in range(n_classes) if abs(float(Wnp[i, k])) > 0.01
        ]
        weights.append(row)

    model = {
        "format": "storyverse-genre-scorer-v1",
        "labels": labels_sorted,
        "vocab": vocab,
        "weights": weights,
        "bias": [round(float(v), 4) for v in b],
    }
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    path = ARTIFACTS / "genre_scorer.json"
    path.write_text(json.dumps(model, separators=(",", ":")), encoding="utf-8")

    manifest_path = ARTIFACTS / "model_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest["genre_scorer"] = {
        "artifact": path.name,
        "size_bytes": path.stat().st_size,
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model": "softmax regression (multinomial logistic), NumPy vectorised",
        "features": f"bag-of-words, top {len(vocab)} tokens, log1p + L2 normalisation",
        "windows": n,
        "train_accuracy": round(train_acc, 3),
        "val_accuracy": round(val_acc, 3),
        "epochs": EPOCHS,
        "learning_rate": LR,
        "train_seconds": round(time.time() - t0, 2),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"genre scorer trained: train_acc={train_acc:.3f} val_acc={val_acc:.3f} "
          f"windows={n} artifact={path} ({path.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
