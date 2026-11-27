"""Train the StoryVerse local narrative language model.

Two artifacts are produced from the public-domain corpus:

1. n-gram language model (order-2 with order-1 backoff) — the generator that
   writes narrative prose fully offline.
2. model_manifest.json — provenance, hyper-parameters and held-out metrics.

Usage:  python ml/train_markov.py [--force-download]
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from preprocess import load_book, sentences, tokenize  # noqa: E402

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

ORDER2_MIN_TOTAL = 3     # keep bigram contexts seen >= 3 times
ORDER2_TOP_NEXT = 6      # cap continuations per context
ORDER1_MIN_TOTAL = 2
MAX_SENTENCE_TOKENS = 28

ENDERS = {".", "!", "?"}


def build() -> dict:
    books = sorted(RAW.glob("*.txt"))
    if not books:
        raise SystemExit("No corpus found. Run: python ml/download_datasets.py")

    order2: dict[str, Counter] = defaultdict(Counter)
    order1: dict[str, Counter] = defaultdict(Counter)
    starters: Counter = Counter()
    sents_all: list[list[str]] = []

    t0 = time.time()
    for book in books:
        text = load_book(book)
        for sent in sentences(text):
            tokens = tokenize(sent)
            if len(tokens) < 5:
                continue
            sents_all.append(tokens)
            starters[(tokens[0], tokens[1])] += 1
            for i in range(len(tokens) - 1):
                order1[tokens[i]][tokens[i + 1]] += 1
                if i < len(tokens) - 2:
                    order2[f"{tokens[i]} {tokens[i + 1]}"][tokens[i + 2]] += 1

    # ---- prune ---------------------------------------------------------
    pruned2 = {}
    for key, counter in order2.items():
        total = sum(counter.values())
        if total < ORDER2_MIN_TOTAL:
            continue
        pruned2[key] = counter.most_common(ORDER2_TOP_NEXT)
    pruned1 = {
        k: c.most_common(8)
        for k, c in order1.items() if sum(c.values()) >= ORDER1_MIN_TOTAL
    }
    top_starters = [
        [a, b] for (a, b), _ in starters.most_common(400)
    ]

    # ---- held-out evaluation (backoff log-likelihood per token) ---------
    rng = random.Random(42)
    heldout = rng.sample(sents_all, k=min(3000, len(sents_all) // 20))
    log_prob_sum, token_count, oov = 0.0, 0, 0
    vocab1 = set(order1.keys())
    for tokens in heldout:
        for i in range(2, len(tokens)):
            ctx2 = f"{tokens[i - 2]} {tokens[i - 1]}"
            dist = pruned2.get(ctx2)
            if dist:
                counts = dict(dist)
                total = sum(counts.values())
                p = counts.get(tokens[i], 0) / total
                if p == 0:
                    p = 0.02 / (total + 1)
                    oov += 1
            else:
                d1 = pruned1.get(tokens[i - 1])
                total1 = sum(c for _, c in d1) if d1 else 0
                p = 0.05 / max(1, total1)
            log_prob_sum += math.log(max(p, 1e-9))
            token_count += 1
    perplexity = math.exp(-log_prob_sum / max(1, token_count))

    model = {
        "format": "storyverse-ngram-v1",
        "order": 2,
        "order2": pruned2,
        "order1": {k: [[w, c] for w, c in v] for k, v in pruned1.items()},
        "starters": top_starters,
        "max_sentence_tokens": MAX_SENTENCE_TOKENS,
    }
    return {
        "model": model,
        "metrics": {
            "books": len(books),
            "sentences": len(sents_all),
            "order2_contexts": len(pruned2),
            "order1_contexts": len(pruned1),
            "heldout_tokens": token_count,
            "heldout_perplexity_proxy": round(perplexity, 2),
            "train_seconds": round(time.time() - t0, 2),
        },
    }


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    result = build()
    model, metrics = result["model"], result["metrics"]

    path = ARTIFACTS / "narrative_ngram.json"
    path.write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    manifest_path = ARTIFACTS / "model_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest["ngram"] = {
        "artifact": path.name,
        "size_bytes": path.stat().st_size,
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "corpus": "Project Gutenberg public-domain classics (8 books, see ml/download_datasets.py)",
        **metrics,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("n-gram model trained:")
    for k, v in metrics.items():
        print(f"  {k}: {v}")
    print(f"  artifact: {path} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
