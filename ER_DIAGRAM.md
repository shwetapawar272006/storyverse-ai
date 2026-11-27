# StoryVerse AI — Entity-Relationship Diagram & Data Dictionary

## 1. ER Diagram

```
                       ┌──────────────┐
                       │    users     │
                       │──────────────│
                       │ id (PK)      │
                       │ display_name │
                       │ created_at   │
                       └──────┬───────┘
                              │ 1:N (optional user_id)
                              ▼
   ┌──────────────────┐ 1:N ┌──────────────┐ 1:N ┌────────────────────┐
   │ user_preferences │     │   stories    │────▶│ narrative_plans    │
   └──────────────────┘     │──────────────│     └────────────────────┘
                            │ id (PK)      │ 1:N ┌────────────────────┐
              ┌─────────────│ user_id (FK) │────▶│  story_branches    │──┐
              │             │ title        │     │────────────────────│  │
              │             │ theme        │     │ parent_branch_id ──┼──┘ (self FK)
              │  1:N        │ premise      │     │ originating_chapter│
              ▼             │ genre/tone/  │     │ is_active          │
   ┌──────────────────┐     │ writing_style│     └────────────────────┘
   │    chapters      │◀────│ protagonist_ │
   │──────────────────│     │  description │ 1:N ┌────────────────────┐
   │ id (PK)          │     │ world_descr. │────▶│  story_events      │
   │ story_id (FK)    │     │ overall_summ.│     │────────────────────│
   │ branch_id (FK)   │     │ current_ch#  │     │ chapter_id (FK)    │
   │ chapter_number   │     │ current_br_id│     │ event_type         │
   │ title / content  │     │ status       │     │ description        │
   │ summary          │     └──────┬───────┘     │ involved_chars (J) │
   │ important_events │            │             │ consequences       │
   │ characters_present│           │             │ importance_score   │
   │ unresolved_quests│            │ 1:N         │ chrono_position    │
   │ choices (J)      │            ▼             └────────────────────┘
   │ continuity_notes │     ┌────────────────────┐
   └───────┬──────────┘     │  user_decisions    │
           │ 1:N            │────────────────────│
           ▼                │ story_id (FK)      │
   ┌──────────────────┐     │ chapter_id (FK)    │
   │  story_memories  │     │ branch_id          │
   │──────────────────│     │ selected_choice    │
   │ id (PK)          │     │ custom_action      │
   │ story_id (FK)    │     │ interpretation     │
   │ chapter_id (FK)  │     │ consequences       │
   │ memory_type ★    │     └────────────────────┘
   │ memory_text      │
   │ structured_data(J)│ 1:N ┌────────────────────┐
   │ importance_score │────▶│  plot_threads      │
   │ valid_from_ch#   │     │────────────────────│
   └──────────────────┘     │ story_id (FK)      │
                            │ branch_id          │
   ┌──────────────────┐     │ title/description  │
   │   characters     │     │ status (open/…)    │
   │──────────────────│     │ clues (J)          │
   │ id (PK)          │     │ introduced_ch#     │
   │ story_id (FK)    │     │ resolved_chapter_id│
   │ name / aliases(J)│     └────────────────────┘
   │ role / ...       │
   │ secrets          │     ┌────────────────────┐
   │ knowledge_state  │     │   world_states     │
   │ inventory (J)    │     │────────────────────│
   │ is_alive         │     │ story_id (FK)      │
   │ first/last_app.# │     │ branch_id          │
   └───────┬──────────┘     │ world_facts (J)    │
           │ 1:N            │ locations (J)      │
           ▼                │ factions (J)       │
   ┌────────────────────┐   │ current_conditions │
   │character_relationships││ active_conflicts(J)│
   │────────────────────│   └────────────────────┘
   │ source_char_id (FK)│
   │ target_char_id (FK)│   ┌────────────────────┐
   │ relationship_type  │   │ story_generations  │
   │ strength / history │   │────────────────────│
   └────────────────────┘   │ story_id (FK)      │
                            │ chapter_id (FK)    │
                            │ provider/model_name│
                            │ generation_status  │
                            │ duration_ms        │
                            │ validation_status  │
                            │ error_message      │
                            └────────────────────┘
```

`★ memory_type ∈ {working, episodic, semantic, narrative}` · `(J)` = JSON-encoded TEXT column

## 2. Relationships Summary

| Relationship | Cardinality | Note |
|---|---|---|
| users → stories | 1:N (optional) | auth is optional for the demo |
| stories → chapters | 1:N | cascade delete; unique per (story, branch, number) |
| stories → characters / events / decisions / memories / branches / threads / plans / generations | 1:N | cascade delete |
| story_branches → chapters | 1:N | `branch_id NULL` = shared trunk chapters |
| story_branches → story_branches | self 1:N | `parent_branch_id` |
| chapters → story_events / story_memories / decisions / generations | 1:N | `ON DELETE SET NULL` preserves history |
| characters ↔ characters | M:N via `character_relationships` | source + target FKs |

## 3. Data Dictionary (key tables)

### stories
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | FK users.id | nullable |
| title | TEXT NOT NULL | ≤ 200 chars |
| theme | TEXT NOT NULL | the user's seed idea |
| premise / overall_summary | TEXT | AI-maintained |
| genre | TEXT indexed | one of 8 supported genres |
| tone / writing_style | TEXT | generation controls |
| protagonist_description / world_description | TEXT | |
| current_chapter_number | INTEGER | rollup of active branch |
| current_branch_id | INTEGER | active branch pointer |
| status | TEXT indexed | draft / ongoing / completed |
| created_at / updated_at | TIMESTAMP | auto |

### chapters
`story_id` FK · `branch_id` FK (nullable) · `chapter_number` · `title` · `content` (full prose) ·
`summary` · `important_events` (JSON) · `characters_present` (JSON) · `unresolved_questions` (JSON) ·
`choices` (JSON — the 3–4 offered next actions, persisted for reload) · `continuity_notes` · `created_at`.
Index: `(story_id, branch_id, chapter_number)`.

### characters
`story_id` FK · `name` · `aliases` (JSON) · `role` (protagonist/ally/antagonist/…) ·
`personality` · `appearance` · `background` · `goals` · `motivations` · `secrets` ·
`current_location` · `current_status` · `knowledge_state` · `inventory` (JSON) ·
`is_alive` BOOL · `first_appearance_chapter` · `last_appearance_chapter`. Upserted by name
(including aliases) — characters are **updated, never duplicated** across chapters.

### story_memories
`memory_type` ∈ working/episodic/semantic/narrative · `memory_text` ·
`structured_data` (JSON) · `importance_score` 0–1 (indexed) · `valid_from_chapter` ·
`chapter_id` FK. This is the four-type memory store driving recall.

### story_events
`event_type` · `description` · `involved_characters` (JSON) · `consequences` ·
`importance_score` (indexed) · `chronological_position` (= chapter number) · `branch_id`.

### user_decisions
`selected_choice` (choice label) XOR `custom_action` (free text) · `interpretation` ·
`consequences` · `chapter_id` · `branch_id` — the audit trail of reader agency.

### story_branches / world_states / plot_threads / narrative_plans / story_generations
Branch tree + per-branch world snapshot (facts, locations, factions, conflicts), open/closed
plot threads with clues, the planner's latest plan, and a full generation audit log
(provider, model, duration, validation outcome, errors).

## 4. Serialization Rules

JSON-typed fields use a custom `JSONText` SQLAlchemy type (TEXT on disk, Python
list/dict in code) for SQLite compatibility. `to_dict()` serializes models for API
responses; Pydantic response schemas (`schemas.py`) validate every payload. The
`StoryGeneration` table records the validation outcome of every AI call.
