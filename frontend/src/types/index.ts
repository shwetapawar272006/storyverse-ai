export interface Choice {
  label: string;
  description?: string;
  consequence_hint?: string;
}

export interface Chapter {
  id: number;
  story_id: number;
  branch_id: number | null;
  chapter_number: number;
  title: string;
  content: string;
  summary?: string;
  important_events?: string[];
  characters_present?: string[];
  unresolved_questions?: string[];
  choices?: Choice[];
  continuity_notes?: string;
  created_at?: string;
}

export interface Branch {
  id: number;
  branch_name: string;
  parent_branch_id: number | null;
  originating_chapter_id?: number | null;
  divergence_description?: string;
  branch_summary?: string;
  is_active: boolean;
  chapter_count?: number;
  created_at?: string;
}

export interface Story {
  id: number;
  title: string;
  theme: string;
  premise?: string;
  genre: string;
  tone?: string;
  writing_style?: string;
  protagonist_description?: string;
  world_description?: string;
  overall_summary?: string;
  current_chapter_number: number;
  current_branch_id: number | null;
  status: string;
  created_at?: string;
  updated_at?: string;
  chapter_count?: number;
  character_count?: number;
  chapters?: Chapter[];
  latest_chapter?: Chapter | null;
  branches?: Branch[];
}

export interface Character {
  id: number;
  name: string;
  aliases?: string[];
  role?: string;
  personality?: string;
  appearance?: string;
  background?: string;
  goals?: string;
  motivations?: string;
  secrets?: string;
  current_location?: string;
  current_status?: string;
  relationships_summary?: string;
  knowledge_state?: string;
  inventory?: string[];
  is_alive: boolean;
  first_appearance_chapter: number;
  last_appearance_chapter: number;
}

export interface Memory {
  id: number;
  memory_type: 'working' | 'episodic' | 'semantic' | 'narrative';
  memory_text: string;
  structured_data?: Record<string, unknown>;
  importance_score: number;
  valid_from_chapter: number;
  chapter_id?: number | null;
  created_at?: string;
}

export interface TimelineItem {
  kind: 'event' | 'decision';
  id: number;
  event_type?: string;
  description?: string;
  selected_choice?: string;
  custom_action?: string;
  interpretation?: string;
  consequences?: string;
  involved_characters?: string[];
  importance_score?: number;
  chapter_id?: number | null;
  branch_id?: number | null;
  created_at?: string;
}

export interface Relationship {
  id: number;
  source_character_id: number;
  target_character_id: number;
  source_name?: string;
  target_name?: string;
  relationship_type: string;
  relationship_strength: number;
  relationship_history?: string;
}

export interface PlotThread {
  id: number;
  title: string;
  description?: string;
  status: string;
  importance_score: number;
  clues?: string[];
  expected_payoff?: string;
  introduced_chapter: number;
}

export interface WorldState {
  world_facts?: string[];
  locations?: { name: string; description?: string }[];
  factions?: string[];
  current_conditions?: string;
  active_conflicts?: string[];
  updated_at?: string;
}

export interface Decision {
  id: number;
  chapter_id?: number | null;
  branch_id?: number | null;
  selected_choice?: string;
  custom_action?: string;
  interpretation?: string;
  consequences?: string;
  created_at?: string;
}

export interface DecisionResponse {
  chapter: Chapter;
  choices: Choice[];
  decision: Decision;
  interpretation: { interpretation: string; consequences: string; tone_shift?: string };
  continuity: { status: string; issues: unknown[] };
  generation?: { provider?: string; model?: string; duration_ms?: number };
}

export interface AIHealth {
  ok: boolean;
  provider: string;
  model?: string;
  demo_mode: boolean;
  message: string;
  setup_help?: string;
}

export interface StoryCreateInput {
  title: string;
  theme: string;
  genre: string;
  tone?: string;
  writing_style?: string;
  protagonist_description?: string;
  supporting_characters?: string;
  world_description?: string;
  chapter_length?: string;
}

export const GENRES = [
  'Fantasy',
  'Mystery',
  'Horror',
  'Science Fiction',
  'Romance',
  'Adventure',
  'Thriller',
  'Historical Fiction',
] as const;
