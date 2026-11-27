"""Dataset acquisition for offline training (public domain, Project Gutenberg).

Downloads the 8-book training corpus into backend/data/raw/. Re-running is
safe: existing files are kept. All works are in the public domain.
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

BOOKS = {
    "alice.txt": ("https://www.gutenberg.org/cache/epub/11/pg11.txt", "Fantasy"),
    "frankenstein.txt": ("https://www.gutenberg.org/cache/epub/84/pg84.txt", "Science Fiction"),
    "timemachine.txt": ("https://www.gutenberg.org/cache/epub/35/pg35.txt", "Science Fiction"),
    "dracula.txt": ("https://www.gutenberg.org/cache/epub/345/pg345.txt", "Horror"),
    "sherlock.txt": ("https://www.gutenberg.org/cache/epub/1661/pg1661.txt", "Mystery"),
    "treasure.txt": ("https://www.gutenberg.org/cache/epub/120/pg120.txt", "Adventure"),
    "dorian.txt": ("https://www.gutenberg.org/cache/epub/174/pg174.txt", "Thriller"),
    "pride.txt": ("https://www.gutenberg.org/cache/epub/1342/pg1342.txt", "Romance"),
}


def download(force: bool = False) -> dict[str, int]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sizes: dict[str, int] = {}
    for name, (url, _genre) in BOOKS.items():
        dest = RAW_DIR / name
        if dest.exists() and dest.stat().st_size > 10_000 and not force:
            sizes[name] = dest.stat().st_size
            continue
        print(f"downloading {name} …")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (StoryVerse-AI training)"})
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
            dest.write_bytes(resp.read())
        sizes[name] = dest.stat().st_size
    return sizes


if __name__ == "__main__":
    force = "--force" in sys.argv
    total = 0
    for name, size in download(force=force).items():
        genre = BOOKS[name][1]
        print(f"  {name:20s} {size:>9,d} bytes  [{genre}]")
        total += size
    print(f"corpus ready: {total:,} bytes across {len(BOOKS)} books -> {RAW_DIR}")
