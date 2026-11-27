"""Preprocessing: clean Gutenberg boilerplate and split into sentences/windows."""
from __future__ import annotations

import re
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def strip_gutenberg(text: str) -> str:
    """Remove Project Gutenberg header/footer and normalise whitespace."""
    m = re.search(r"\*\*\*\s*START OF (THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*", text, re.IGNORECASE | re.DOTALL)
    if m:
        text = text[m.end():]
    m = re.search(r"\*\*\*\s*END OF (THE|THIS) PROJECT GUTENBERG EBOOK", text, re.IGNORECASE)
    if m:
        text = text[:m.start()]
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def load_book(path: Path) -> str:
    return strip_gutenberg(path.read_text(encoding="utf-8", errors="ignore"))


def tokenize(text: str) -> list[str]:
    """Lowercase tokens; punctuation kept as tokens; sentence enders are . ! ?"""
    return re.findall(r"[a-zA-Z']+|[.,!?;:]", text.lower())


def sentences(text: str) -> list[str]:
    """Split cleaned text into sentences (>= 4 words)."""
    parts = re.split(r"(?<=[.!?])\s+", text.replace("\n", " "))
    return [s.strip() for s in parts if len(s.split()) >= 4]


def windows(text: str, size: int = 200, step: int = 100) -> list[str]:
    """Fixed-size word windows used to train the genre scorer."""
    words = re.findall(r"[A-Za-z']+", text)
    return [" ".join(words[i:i + size]) for i in range(0, len(words) - size, step)]
