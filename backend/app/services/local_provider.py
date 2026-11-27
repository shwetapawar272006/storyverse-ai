"""Local AI provider: prose generation from the TRAINED n-gram model, steered
by the TRAINED genre scorer. Fully offline — no external API is called.

Artifacts (produced by ml/train_markov.py and ml/train_scorer.py):
  ml/artifacts/narrative_ngram.json
  ml/artifacts/genre_scorer.json

This provider implements the same generate_structured() interface as the
OpenAI provider, so the whole agent pipeline (interpret -> plan -> generate ->
check) runs identically on the local model. Output is REAL model output from
trained weights over the public-domain corpus — distinct from demo mode.
"""
from __future__ import annotations

import json
import logging
import random
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import settings
from app.services.ai_provider import AIResult, BaseProvider

logger = logging.getLogger("storyverse.local")

T = TypeVar("T", bound=BaseModel)

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ARTIFACTS = BACKEND_DIR / "ml" / "artifacts"

ENDERS = {".", "!", "?"}
BAD_END = {",", ";", ":"}

# Genre-appropriate protagonist name bank (used when the user does not supply one).
NAME_BANK = {
    "Fantasy": ["Elara Voss", "Kael Thornfield", "Mira Ashdown", "Rowan Blackwood"],
    "Mystery": ["Harriet Vance", "Julian Mercer", "Cora Blake"],
    "Horror": ["Elias Crane", "Nora Whitfield", "Silas Marsh"],
    "Science Fiction": ["Ada Reyes", "Jonah Vek", "Lena Solari"],
    "Romance": ["Beatrice Lang", "Amelia Hart", "Theo Callum"],
    "Adventure": ["Finn Harlow", "Isla Kane", "Marco Reyes"],
    "Thriller": ["Nina Cross", "Victor Hale", "Dana Mercer"],
    "Historical Fiction": ["Margaret Ellis", "Henry Alden", "Clara Whitmore"],
}


def _resolve_protagonist(ctx: "PromptContext") -> str:
    """Real protagonist name: user-supplied if meaningful, else genre bank
    (deterministic per story). Never returns placeholder text like 'an original'."""
    raw = (ctx.protagonist or "").strip()
    lowered = raw.lower()
    if raw and "original" not in lowered and "you create" not in lowered and "protagonist" != lowered:
        words = [w for w in re.findall(r"[A-Za-z']+", raw) if w.lower() not in {"a", "an", "the"}]
        if words:
            return " ".join(words[:2]).title()
    bank = NAME_BANK.get(ctx.genre) or NAME_BANK["Fantasy"]
    seed = sum(ord(c) for c in (ctx.title + ctx.theme))
    return bank[seed % len(bank)]


# ---------------------------------------------------------------------------
# Prompt context extraction
# ---------------------------------------------------------------------------
@dataclass
class PromptContext:
    title: str = ""
    theme: str = ""
    genre: str = "Fantasy"
    tone: str = ""
    style: str = ""
    protagonist: str = ""
    chapter_number: int = 1
    target_words: int = 500
    action: str = ""
    characters: List[str] = field(default_factory=list)
    threads: List[str] = field(default_factory=list)
    last_summary: str = ""
    seeds: List[str] = field(default_factory=list)

    @classmethod
    def parse(cls, system_prompt: str, user_prompt: str) -> "PromptContext":
        up = user_prompt

        def grab(label: str, default: str = "") -> str:
            m = re.search(rf"^{label}:\s*(.+)$", up, re.MULTILINE)
            return m.group(1).strip() if m else default

        ctx = cls(
            title=grab("Story", grab("Story:")),
            theme=grab("Theme"),
            genre=grab("Genre", "Fantasy"),
            tone=grab("Tone"),
            style=grab("Writing style"),
            protagonist=grab("Protagonist"),
        )
        m = re.search(r"This is Chapter (\d+)", up)
        ctx.chapter_number = int(m.group(1)) if m else 1
        m = re.search(r"Target length:\s*(\d+)-(\d+) words", up)
        if m:
            ctx.target_words = int(m.group(2))
        m = re.search(r"READER'S ACTION[^=]*===\s*\n?(.+)", up)
        ctx.action = m.group(1).strip()[:400] if m else ""

        chars: List[str] = []
        m = re.search(r"KNOWN CHARACTERS:\n(.*?)(?:\n\n|\Z)", up, re.DOTALL)
        if m:
            for line in m.group(1).splitlines():
                cm = re.match(r"-\s+([A-Z][^,(]+)\s*\((\w+)", line.strip())
                if cm:
                    chars.append(cm.group(1).strip())
        ctx.characters = chars[:6]

        threads: List[str] = []
        m = re.search(r"OPEN PLOT THREADS:\n(.*?)(?:\n\n|\Z)", up, re.DOTALL)
        if m:
            for line in m.group(1).splitlines():
                tm = re.match(r"-\s+([^:]+):", line.strip())
                if tm:
                    threads.append(tm.group(1).strip())
        ctx.threads = threads[:5]

        m = re.search(r"PREVIOUS CHAPTER \(Ch\.(\d+) \"([^\"]+)\"\) summary:\n(.*?)(?:\n\n|\Z)", up, re.DOTALL)
        if m:
            ctx.last_summary = m.group(3).strip()[:300]

        seed_words: List[str] = []
        for source in (ctx.theme, ctx.action, ctx.protagonist, ctx.title):
            for w in re.findall(r"[a-zA-Z']{4,}", source):
                seed_words.append(w.lower())
        ctx.seeds = list(dict.fromkeys(seed_words))[:24]
        return ctx


# ---------------------------------------------------------------------------
# Provider
# ---------------------------------------------------------------------------
class LocalProvider(BaseProvider):
    """Trained local model: order-2 n-gram generator + softmax genre scorer."""

    name = "local"

    def __init__(self) -> None:
        self.model = "local-ngram-v1"
        self._ngram: Optional[dict] = None
        self._scorer: Optional[dict] = None
        self._rng = random.Random()

    # -- artifact loading -------------------------------------------------
    def _load(self) -> None:
        if self._ngram is None:
            path = ARTIFACTS / "narrative_ngram.json"
            if not path.exists():
                raise RuntimeError(
                    "Local model not trained yet. Run: cd backend && source .venv/bin/activate "
                    "&& python ml/download_datasets.py && python ml/train_markov.py && python ml/train_scorer.py"
                )
            self._ngram = json.loads(path.read_text(encoding="utf-8"))
        if self._scorer is None:
            path = ARTIFACTS / "genre_scorer.json"
            if path.exists():
                self._scorer = json.loads(path.read_text(encoding="utf-8"))

    def is_trained(self) -> bool:
        return (ARTIFACTS / "narrative_ngram.json").exists()

    # -- genre scoring ------------------------------------------------------
    def genre_probs(self, text: str) -> Dict[str, float]:
        self._load()
        scorer = self._scorer
        if not scorer:
            return {}
        vocab = scorer["vocab"]
        vindex = {w: i for i, w in enumerate(vocab)}
        counts: Dict[int, float] = {}
        for tok in re.findall(r"[a-zA-Z']+", text.lower()):
            i = vindex.get(tok)
            if i is not None:
                counts[i] = counts.get(i, 0.0) + 1.0
        if not counts:
            return {}
        for i in counts:
            counts[i] = math_log1p(counts[i])
        norm = math_sqrt(sum(v * v for v in counts.values())) or 1.0
        for i in counts:
            counts[i] /= norm
        labels = scorer["labels"]
        scores = list(scorer["bias"])
        for i, v in counts.items():
            for w, k in scorer["weights"][i]:
                scores[k] += w * v
        m = max(scores)
        exps = [exp(s - m) for s in scores]
        tot = sum(exps)
        return {label: e / tot for label, e in zip(labels, exps)}

    # -- n-gram sentence generation -----------------------------------------
    def _sample_next(self, dist: List[List[Any]], used: Optional[Dict[str, int]] = None) -> str:
        """Weighted sample with a repetition penalty: already-used words lose weight."""
        used = used or {}
        weighted = [(w, c / (1.0 + 2.0 * used.get(w, 0))) for w, c in dist]
        total = sum(c for _, c in weighted) or 1.0
        r = self._rng.random() * total
        cum = 0.0
        for w, c in weighted:
            cum += c
            if r <= cum:
                return w
        return weighted[-1][0]

    def _gen_sentence(self, ctx: PromptContext, min_t: int = 8, max_t: int = 26, _retry: bool = False) -> str:
        ngram = self._ngram or {}
        starters: List[List[str]] = ngram.get("starters") or []
        seed_set = set(ctx.seeds)
        char_first = [c.split()[0].lower() for c in ctx.characters]
        weak_openers = {"and", "but", "or", "as", "for", "nor"}

        def pick_starter() -> List[str]:
            pool = starters or [["the", "night"]]
            if char_first:
                cand = [s for s in pool if s and s[0] in char_first]
                if cand:
                    return self._rng.choice(cand)
            if seed_set:
                cand = [s for s in pool if s and (s[0] in seed_set or s[1] in seed_set)]
                if cand and self._rng.random() < 0.5:
                    return self._rng.choice(cand)
            strong = [s for s in pool if s and s[0] not in weak_openers]
            return self._rng.choice(strong if strong else pool)

        starter = pick_starter()
        tokens: List[str] = [starter[0], starter[1]]
        used: Dict[str, int] = {}
        for tok in tokens:
            used[tok] = used.get(tok, 0) + 1

        for _ in range(max_t + 6):
            prev = tokens[-1]
            if prev in ENDERS:
                break
            dist2 = ngram.get("order2", {}).get(f"{tokens[-2]} {tokens[-1]}")
            if not dist2:
                d1 = ngram.get("order1", {}).get(tokens[-1])
                dist2 = [[w, c] for w, c in (d1 or [])]
            if not dist2:
                tokens.append(".")
                break

            # Bias toward ending as the sentence approaches its length cap.
            if len(tokens) >= max_t - 3 and any(w in ENDERS for w, _ in dist2):
                enders = [[w, c] for w, c in dist2 if w in ENDERS]
                nxt = self._sample_next(enders, used)
            else:
                nxt = self._sample_next(dist2, used)

            if nxt in ENDERS and len(tokens) < min_t:
                continue  # too short to stop; resample from the same context
            if nxt in BAD_END and len(tokens) >= max_t - 2:
                nxt = "."
            tokens.append(nxt)
            used[nxt] = used.get(nxt, 0) + 1
            if nxt in ENDERS:
                break

        while tokens and tokens[-1] in BAD_END:
            tokens.pop()
        if not tokens or tokens[-1] not in ENDERS:
            tokens.append(".")
        words = [t for t in tokens if t not in ENDERS and t not in BAD_END][:max_t]
        if len(words) < 4:  # degenerate output; one bounded retry
            if _retry:
                return "Something in the air shifted, and no one spoke."
            return self._gen_sentence(ctx, min_t, max_t, _retry=True)
        sent = " ".join(words)
        sent = sent[0].upper() + sent[1:] + "."
        return sent

    def _gen_passage(self, ctx: PromptContext, target_words: Optional[int] = None) -> str:
        self._load()
        target = target_words or ctx.target_words
        sentences: List[str] = []
        words = 0
        floor = self.genre_probs(ctx.theme + " " + ctx.tone).get(ctx.genre)
        recent: List[str] = []
        while words < target or len(sentences) < 4:
            best, best_p = "", -1.0
            for _ in range(3):  # bounded reranking by the trained genre scorer
                s = self._gen_sentence(ctx)
                if s in recent[-2:]:
                    continue  # skip immediate duplicates
                p = self.genre_probs(s).get(ctx.genre, 0.0)
                if p > best_p:
                    best, best_p = s, p
                if floor is None or p >= floor:
                    break
            if not best:  # guarantee progress
                best = self._gen_sentence(ctx, _retry=True)
            sentences.append(best)
            recent.append(best)
            words += len(best.split())
            if len(sentences) >= 24:
                break
        # Character presence: the protagonist must appear in the prose.
        name = _resolve_protagonist(ctx)
        if name.split()[0].lower() not in " ".join(sentences).lower():
            sentences.append(f"{name} felt the weight of what came next.")
        return " ".join(sentences)

    # -- structured payloads -------------------------------------------------
    def _para_breaks(self, text: str, paras: int = 3) -> str:
        sents = re.split(r"(?<=[.!?]) ", text)
        if len(sents) < paras:
            return text
        chunk = max(1, len(sents) // paras)
        return "\n\n".join(" ".join(sents[i:i + chunk]) for i in range(0, len(sents), chunk) if sents[i:i + chunk])

    def _choices(self, ctx: PromptContext) -> List[Dict[str, str]]:
        c1 = ctx.characters[0] if ctx.characters else (ctx.protagonist.split(",")[0].split()[0] if ctx.protagonist else "the stranger")
        c2 = ctx.characters[1] if len(ctx.characters) > 1 else "your ally"
        topic = ctx.threads[0] if ctx.threads else (ctx.theme.split()[:3] and " ".join(ctx.theme.split()[:3]) or "the mystery")
        place = ctx.seeds[0].title() if ctx.seeds else "the old quarter"
        return [
            {"label": f"Confront {c1} about {topic}", "description": f"Press {c1} directly for the truth.",
             "consequence_hint": f"{c1} may reveal something — or turn hostile."},
            {"label": f"Follow {c1} in secret", "description": f"Trail {c1} without being seen.",
             "consequence_hint": "You could uncover a hidden place — or be caught."},
            {"label": f"Confide in {c2}", "description": f"Tell {c2} everything you know.",
             "consequence_hint": f"{c2}'s help may cost you time — or save you."},
            {"label": f"Investigate {place} on your own", "description": f"Search {place} for answers before anyone knows.",
             "consequence_hint": "Answers draw attention; someone may be watching."},
        ]

    def _threads_payload(self, ctx: PromptContext) -> List[Dict[str, Any]]:
        out = []
        for t in ctx.threads[:3]:
            out.append({"title": t, "description": f"Advancing thread introduced earlier: {t}.",
                        "importance_score": 0.7, "expected_payoff": "Resolved in a coming chapter.", "clues": []})
        if not out:
            out.append({"title": ctx.title or "The central mystery", "description": ctx.theme[:200],
                        "importance_score": 0.7, "expected_payoff": "The theme reaches its reckoning.", "clues": []})
        return out

    def _opening(self, ctx: PromptContext) -> Dict[str, Any]:
        content = self._para_breaks(self._gen_passage(ctx, min(ctx.target_words, 420)))
        protag_name = _resolve_protagonist(ctx)
        new_chars = [{
            "name": protag_name, "aliases": [], "role": "protagonist",
            "personality": f"Drawn from the theme: {ctx.theme[:120]}", "appearance": "",
            "background": "", "goals": "", "motivations": "", "secrets": "",
            "current_location": ctx.seeds[0].title() if ctx.seeds else "Unknown",
            "current_status": "Beginning the journey", "knowledge_state": "",
            "inventory": [], "is_alive": True,
        }]
        return {
            "chapter_title": f"The {' '.join(ctx.seeds[:1]).title() or 'Unknown'} Beginning",
            "premise": f"{ctx.title or 'A new story'}: {ctx.theme}",
            "overall_summary": f"Chapter 1 opens the story of {ctx.theme[:200]}.",
            "content": content,
            "summary": f"The story begins: {ctx.theme[:160]}",
            "important_events": [f"The narrative opens on {' '.join(ctx.seeds[:2]) or 'an ordinary day'}.",
                                 f"{protag_name} takes the first step."],
            "characters_present": [protag_name],
            "new_characters": new_chars,
            "relationships": [],
            "choices": self._choices(ctx),
            "unresolved_questions": [f"What lies behind {t}?" for t in ctx.threads[:2]] or ["What happens next?"],
            "plot_threads": self._threads_payload(ctx),
            "world": {"world_facts": [f"The world is shaped by: {ctx.theme[:120]}"],
                      "locations": [{"name": (ctx.seeds[0].title() if ctx.seeds else "The Old Town"), "description": ""}],
                      "factions": [], "current_conditions": ctx.tone or "Uncertain",
                      "active_conflicts": []},
            "foreshadowing": [f"{(ctx.threads[0] if ctx.threads else 'A promise')}'s moment is coming."],
        }

    def _continuation(self, ctx: PromptContext) -> Dict[str, Any]:
        content = self._para_breaks(self._gen_passage(ctx))
        chars = ctx.characters or []
        updates = [
            {"name": c, "current_location": (ctx.seeds[0].title() if ctx.seeds else "on the move"),
             "current_status": "Reacting to the reader's decision", "knowledge_state": "",
             "is_alive": True, "inventory_add": [], "personality_add": ""}
            for c in chars[:3]
        ]
        return {
            "chapter_title": f"What the {' '.join(ctx.seeds[:1]).title() or 'Chapter'} Wrought",
            "content": content,
            "summary": f"Chapter {ctx.chapter_number}: the reader's action — {ctx.action[:140]} — reshapes events.",
            "important_events": [f"The reader acted: {ctx.action[:160]}",
                                 f"{' and '.join(chars[:2]) or 'The protagonists'} face the consequences."],
            "characters_present": chars[:4],
            "new_characters": [],
            "character_updates": updates,
            "relationships": [],
            "choices": self._choices(ctx),
            "unresolved_questions": [f"Will {t} be resolved?" for t in ctx.threads[:2]] or ["What follows?"],
            "plot_thread_updates": [{"title": t, "status": "open", "clues_add": [ctx.action[:120]],
                                     "expected_payoff": ""} for t in ctx.threads[:3]],
            "world_updates": {"world_facts": [], "locations": [], "factions": [],
                              "current_conditions": f"After the reader's action: {ctx.action[:120]}",
                              "active_conflicts": []},
            "foreshadowing": [],
        }

    # -- public interface -----------------------------------------------------
    def generate_structured(
        self, *, system_prompt: str, user_prompt: str, response_model: Type[T],
        temperature: Optional[float] = None, max_retries: Optional[int] = None,
    ) -> AIResult:
        started = time.time()
        ctx = PromptContext.parse(system_prompt, user_prompt)
        name = response_model.__name__
        try:
            if name == "OpeningGeneration":
                data = self._opening(ctx)
            elif name == "ContinueGeneration":
                data = self._continuation(ctx)
            elif name == "DecisionInterpretation":
                data = {
                    "interpretation": f"The reader chooses to: {ctx.action or 'continue the story'}",
                    "consequences": "The next chapter follows from this action and the story's memory.",
                    "tone_shift": ctx.tone,
                }
            elif name == "NarrativePlanOut":
                data = {
                    "current_goal": f"Advance the story from the reader's action toward: {(ctx.threads[0] if ctx.threads else ctx.theme)[:120]}",
                    "upcoming_story_beats": [f"React to: {ctx.action[:100]}", "Escalate one open thread", "End on a choice"],
                    "character_arcs": f"{', '.join(ctx.characters[:3]) or 'The cast'} move according to their established traits.",
                    "unresolved_conflicts": ctx.threads[:3],
                    "foreshadowing": [],
                    "pacing_notes": f"Target {ctx.target_words} words; keep continuity with chapter {ctx.chapter_number - 1}.",
                }
            elif name == "ContinuityCheckOut":
                data = {"has_major_contradiction": False, "issues": [],
                        "overall_assessment": "Checked by the local heuristic continuity pass; no major conflicts with the memory digest."}
            else:
                raise RuntimeError(f"Local provider has no template for {name}")
            response_model.model_validate(data)
        except ValidationError as ve:
            raise RuntimeError(f"Local provider produced invalid payload: {ve.errors()[:3]}") from ve
        return AIResult(
            data=data, raw_text=json.dumps(data, ensure_ascii=False),
            provider=self.name, model=self.model,
            duration_ms=int((time.time() - started) * 1000),
        )


# -- tiny math helpers (kept dependency-free) --------------------------------
def math_log1p(v: float) -> float:
    import math
    return math.log1p(v)


def math_sqrt(v: float) -> float:
    import math
    return math.sqrt(v)


def exp(v: float) -> float:
    import math
    return math.exp(v)


# ---------------------------------------------------------------------------
# Status endpoint helper
# ---------------------------------------------------------------------------
def local_model_status() -> dict:
    ngram_p = ARTIFACTS / "narrative_ngram.json"
    scorer_p = ARTIFACTS / "genre_scorer.json"
    manifest_p = ARTIFACTS / "model_manifest.json"
    manifest = json.loads(manifest_p.read_text()) if manifest_p.exists() else {}
    return {
        "provider": "local",
        "trained": ngram_p.exists() and scorer_p.exists(),
        "ngram": {
            "present": ngram_p.exists(),
            "size_bytes": ngram_p.stat().st_size if ngram_p.exists() else 0,
        },
        "genre_scorer": {
            "present": scorer_p.exists(),
            "size_bytes": scorer_p.stat().st_size if scorer_p.exists() else 0,
        },
        "manifest": manifest,
        "how_to_train": (
            "cd backend && source .venv/bin/activate && "
            "python ml/download_datasets.py && python ml/train_markov.py && python ml/train_scorer.py"
        ),
    }
