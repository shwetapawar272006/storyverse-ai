"""Demonstration-mode content (AI_PROVIDER=demo).

Deterministic sample payloads so the full app can be exercised without an
API key. This is clearly labelled "Demonstration Mode" everywhere in the UI —
it is sample narrative, NOT live AI generation.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Type

from pydantic import BaseModel

from app.services import ai_models


def _field(user_prompt: str, label: str) -> str:
    m = re.search(rf"{label}:\s*(.+)", user_prompt)
    return m.group(1).strip() if m else ""


def _reader_action(user_prompt: str) -> str:
    m = re.search(r"READER'S ACTION \(must drive this chapter\)\s*===\n(.+)", user_prompt)
    return m.group(1).strip()[:400] if m else "the reader's chosen action"


def _chapter_number(user_prompt: str) -> int:
    m = re.search(r"This is Chapter (\d+)", user_prompt)
    return int(m.group(1)) if m else 1


_DEMO_CHARACTERS = [
    {
        "name": "Elara Voss",
        "aliases": ["Elle"],
        "role": "protagonist",
        "personality": "Curious, stubborn, quietly brave; hides doubt behind dry humor.",
        "appearance": "Late twenties, wind-tangled dark hair, a silver compass ring she never removes.",
        "background": "A cartographer's apprentice who inherited her missing mentor's unfinished atlas.",
        "goals": "Finish the atlas and find out what happened to her mentor.",
        "motivations": "Loyalty to her mentor; a need to prove the maps are real.",
        "secrets": "She copied one map page that was meant to be destroyed.",
        "current_location": "The Harbourlight Archives",
        "current_status": "Determined, but being watched",
        "knowledge_state": "Knows the atlas pages point somewhere that shouldn't exist.",
        "inventory": ["unfinished atlas", "silver compass ring", "muted lantern"],
        "is_alive": True,
    },
    {
        "name": "Professor Alistair Finch",
        "aliases": ["Alistair"],
        "role": "antagonist",
        "personality": "Charming, evasive, brilliant; smiles a beat too late.",
        "appearance": "Sixty, silver beard trimmed sharp, ink-stained fingers, a heavy brass key on his watch chain.",
        "background": "Once the finest cartographer of his generation; disappeared from public life a decade ago.",
        "goals": "Control who reaches what the maps reveal.",
        "motivations": "Guilt over an expedition he should have stopped.",
        "secrets": "He was on the last expedition that took Elara's mentor.",
        "current_location": "His laboratory beneath the Archives",
        "current_status": "Cultivating Elara's trust",
        "knowledge_state": "Suspects Elara has the copied page.",
        "inventory": ["heavy brass key", "missing research notes"],
        "is_alive": True,
    },
    {
        "name": "Tobin Grey",
        "aliases": ["Tobin"],
        "role": "ally",
        "personality": "Loyal, cautious, talks too much when nervous.",
        "appearance": "Round-faced, ink-smudged apron, spectacles mended with wire.",
        "background": "An archivist's clerk who covers for Elara's after-hours research.",
        "goals": "Keep his job and his friend alive.",
        "motivations": "Genuine friendship; terror of the sea-things in old charts.",
        "secrets": "",
        "current_location": "The Harbourlight Archives",
        "current_status": "Nervous, keeping watch",
        "knowledge_state": "Knows someone searched Elara's desk.",
        "inventory": ["archive keys", "pocket of biscuit crumbs"],
        "is_alive": True,
    },
]

_DEMO_CHOICES = [
    {"label": "Trust Professor Finch", "description": "Accept his offer of help and share what the atlas shows.",
     "consequence_hint": "Could unlock the archive vault — or hand him the last piece he needs."},
    {"label": "Investigate his laboratory", "description": "Sneak beneath the Archives while he speaks.",
     "consequence_hint": "The brass key opened something down there; you might see what."},
    {"label": "Confront him about the missing research", "description": "Ask him directly about the stolen notes.",
     "consequence_hint": "He may deny it, flee, or reveal how much he knows."},
    {"label": "Leave and seek help", "description": "Walk out and find Tobin at the harbour.",
     "consequence_hint": "Safer, but he will know you went — and the vault may be emptied."},
]


def _opening_payload(user_prompt: str) -> Dict[str, Any]:
    title = _field(user_prompt, "Story") or "The Unfinished Atlas"
    theme = _field(user_prompt, "Theme") or "an unfinished map that points somewhere impossible"
    content = (
        "The Harbourlight Archives smelled of salt, dust, and old decisions. "
        "Elara Voss had spent three years among its shelves learning every creak of its stairs, "
        "and tonight every creak seemed to be listening back.\n\n"
        "On the reading table before her lay her mentor's unfinished atlas — the one the Guild "
        " swore had been destroyed. Its final page showed a coastline that ended mid-stroke, "
        "and beyond it, in ink that shimmered faintly like fish-scale, a single word: 'Here.'\n\n"
        "\"You shouldn't have brought that out where others can see it,\" said Tobin Grey from "
        "the doorway, biscuit crumbs trembling on his apron. \"Someone searched your desk again. "
        "They knew which drawer.\"\n\n"
        "Before Elara could answer, the lamps guttered — all but one. A tall figure stepped out "
        "of the dark between the map cases, silver beard sharp as a definition line. "
        "Professor Alistair Finch, who had not been seen in public for a decade, regarded her "
        "with a smile that arrived a beat too late.\n\n"
        "\"Elara Voss,\" he said warmly. \"Your mentor had such faith in you. Perhaps too much. "
        "Perhaps... exactly enough. Show me the atlas, and I can protect what he left behind.\"\n\n"
        "The harbour bell rang once, far below. Elara's hand closed around her compass ring. "
        "Whatever she did next would decide whether the last page of the atlas stayed blank — "
        "or found its coast."
    )
    return {
        "chapter_title": "The Archive That Listens",
        "premise": f"{title}: {theme}. Elara Voss inherits her missing mentor's forbidden atlas and draws the attention of the one man who knows what its last page shows.",
        "overall_summary": "Elara Voss, a cartographer's apprentice in the harbour city, discovers that her missing mentor's unfinished atlas points to a place that should not exist. Professor Alistair Finch — vanished for a decade — appears and offers protection that feels like a trap, while her friend Tobin warns that someone has been searching her things.",
        "content": content,
        "summary": "In the Harbourlight Archives, Elara reveals her mentor's unfinished atlas, which points to an impossible coastline. Tobin warns that someone searched her desk. Professor Finch, missing for ten years, appears and demands to see the atlas, offering help that may be a trap.",
        "important_events": [
            "Elara brings the forbidden unfinished atlas to the Archives reading table",
            "Tobin reveals someone searched Elara's desk",
            "Professor Finch appears after a decade and offers to protect the atlas",
        ],
        "characters_present": ["Elara Voss", "Tobin Grey", "Professor Alistair Finch"],
        "new_characters": _DEMO_CHARACTERS,
        "relationships": [
            {"source": "Elara Voss", "target": "Tobin Grey", "relationship_type": "ally",
             "relationship_strength": 0.8, "relationship_history": "Long friendship; Tobin covers for her research."},
            {"source": "Elara Voss", "target": "Professor Alistair Finch", "relationship_type": "rival",
             "relationship_strength": 0.4, "relationship_history": "Finch claims he was her mentor's colleague; his offer feels like a snare."},
        ],
        "choices": _DEMO_CHOICES,
        "unresolved_questions": [
            "What happened to Elara's mentor?",
            "What does Finch's brass key open beneath the Archives?",
            "Who has been searching Elara's desk?",
        ],
        "plot_threads": [
            {"title": "The Missing Mentor", "description": "Elara's mentor vanished after drawing the atlas's final coast.",
             "importance_score": 0.9, "expected_payoff": "The atlas leads to the truth of his disappearance.", "clues": ["The atlas was sworn destroyed, yet survives."]},
            {"title": "Finch's Missing Research", "description": "Notes were stolen from the Guild; Finch's response will matter.",
             "importance_score": 0.7, "expected_payoff": "The theft connects to the last expedition.", "clues": []},
        ],
        "world": {
            "world_facts": [
                "The Harbourlight Archives restricts access to old sea charts after dark.",
                "The Guild swears the unfinished atlas was destroyed years ago.",
            ],
            "locations": [
                {"name": "The Harbourlight Archives", "description": "A stone labyrinth of maps above the harbour."},
                {"name": "Finch's Laboratory", "description": "A hidden room beneath the Archives, behind a brass lock."},
            ],
            "factions": ["The Cartographers' Guild", "The Harbourlight Archive keepers"],
            "current_conditions": "Night; fog rolling in from the harbour; the lamps unstable.",
            "active_conflicts": ["Finch wants the atlas; Elara does not yet know if she can trust him."],
        },
        "foreshadowing": ["The last page's shimmering ink is not ordinary ink."],
    }


def _continuation_payload(user_prompt: str) -> Dict[str, Any]:
    number = _chapter_number(user_prompt)
    action = _reader_action(user_prompt)
    action_short = action[:160]
    if number == 2:
        content = (
            f"Elara chose her path, and the Archive seemed to lean in to watch.\n\n{action_short}...\n\n"
            "The decision carried her along the shadowed stacks, past map cases full of drowned "
            "coastlines, with Tobin's whispered warnings trailing behind her like loose thread. "
            "Somewhere beneath the floorboards, a lock the weight of a heart turned over.\n\n"
            "By the time the lamps steadied, Elara stood at the top of the hidden stair with a "
            "choice ashore and a tide of questions below — and the last page of the atlas warm "
            "against her palm, as if it already knew how the night would end."
        )
        title = "The Turn of the Brass Key"
    else:
        content = (
            f"Elara held to her resolve: {action_short}...\n\n"
            "The night pressed close around the Archives, and every step forward cost something — "
            "certainty, safety, or the comfortable story she had told herself about her mentor's "
            "disappearance. Tobin kept pace at her shoulder, Spectacles fogged, voice low: "
            "\"Whatever you're about to do, do it before the bell rings twice.\"\n\n"
            "The bell rang once.\n\n"
            "What Elara found at the turning of the stair was not an answer but a sharper question, "
            "written in her mentor's hand on the last page of the atlas: a single line — 'Do not let "
            "Finch read it aloud.'"
        )
        title = f"What the Tide Brought Back"
    return {
        "chapter_title": title,
        "content": content,
        "summary": f"Chapter {number}: acting on the reader's decision — {action_short} — Elara moves through the night while Finch and Tobin watch, and the atlas reveals a warning in her mentor's hand.",
        "important_events": [
            f"Elara acted on a decision: {action_short}",
            "A hidden lock turned beneath the Archives",
            "A new warning in her mentor's handwriting surfaced",
        ],
        "characters_present": ["Elara Voss", "Tobin Grey", "Professor Alistair Finch"],
        "new_characters": [],
        "character_updates": [
            {"name": "Elara Voss", "current_location": "The hidden stair beneath the Archives",
             "current_status": "Committed to her decision, wary", "knowledge_state": "Knows her mentor warned her about Finch reading the atlas aloud.",
             "is_alive": True, "inventory_add": [], "personality_add": ""},
            {"name": "Professor Alistair Finch", "current_location": "Reading room above the hidden stair",
             "current_status": "Watching Elara's move", "knowledge_state": "Increasingly certain she has the copied page.",
             "is_alive": True, "inventory_add": [], "personality_add": ""},
        ],
        "relationships": [
            {"source": "Elara Voss", "target": "Tobin Grey", "relationship_type": "ally",
             "relationship_strength": 0.85, "relationship_history": "Tobin stood by her during the decision, warnings and all."},
        ],
        "choices": _DEMO_CHOICES,
        "unresolved_questions": ["Why must the atlas never be read aloud?", "What does the brass key unlock?"],
        "plot_thread_updates": [
            {"title": "The Missing Mentor", "status": "open", "clues_add": ["A warning in the mentor's handwriting: 'Do not let Finch read it aloud.'"],
             "expected_payoff": "The atlas leads to the truth of his disappearance."},
        ],
        "world_updates": {
            "world_facts": ["The archive lamps dim whenever the hidden stair is opened."],
            "locations": [{"name": "The Hidden Stair", "description": "A narrow stair beneath the reading room, ending at a brass lock."}],
            "factions": ["The Cartographers' Guild", "The Harbourlight Archive keepers"],
            "current_conditions": "Deep night; the fog has reached the windows.",
            "active_conflicts": ["Finch is maneuvering to see the atlas; Elara is deciding how much to reveal."],
        },
        "foreshadowing": ["The bell rings twice when it matters."],
    }


def demo_payload_for(model_cls: Type[BaseModel], user_prompt: str) -> Dict[str, Any]:
    name = model_cls.__name__
    if name == "OpeningGeneration":
        return _opening_payload(user_prompt)
    if name == "ContinueGeneration":
        return _continuation_payload(user_prompt)
    if name == "DecisionInterpretation":
        action = _reader_action(user_prompt) or "the chosen action"
        return {
            "interpretation": f"The reader chooses to {action[0].lower() + action[1:]}",
            "consequences": "This choice will pull Elara deeper into the mystery and change who trusts her.",
            "tone_shift": "Tension rising",
        }
    if name == "NarrativePlanOut":
        return {
            "current_goal": "Advance the story faithfully from the reader's action while building toward the atlas mystery.",
            "upcoming_story_beats": ["React to the reader's action", "Escalate the Finch tension", "Reveal one new clue"],
            "character_arcs": "Elara grows more decisive; Tobin's loyalty is tested; Finch's charm shows cracks.",
            "unresolved_conflicts": ["Can Finch be trusted?", "What happened to the mentor?"],
            "foreshadowing": ["The harbour bell rings twice when it matters."],
            "pacing_notes": "Keep momentum; end on a choice-worthy beat.",
        }
    if name == "ContinuityCheckOut":
        return {"has_major_contradiction": False, "issues": [],
                "overall_assessment": "Draft is consistent with established facts."}
    # Generic empty-but-valid fallback for any other schema
    fields = {}
    for fname, finfo in model_cls.model_fields.items():
        if finfo.default is not None or finfo.default_factory is not None:
            continue
        if fname == "choices":
            fields[fname] = _DEMO_CHOICES
        else:
            fields[fname] = "" if finfo.annotation is str else []
    return fields
