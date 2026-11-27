/**
 * API client for the StoryVerse AI backend.
 * All requests go to /api/* which Vite proxies to FastAPI on :8000.
 * No API keys ever live in the frontend.
 */

export class ApiError extends Error {
  status: number;
  help?: string;
  kind?: string;

  constructor(message: string, status: number, help?: string, kind?: string) {
    super(message);
    this.status = status;
    this.help = help;
    this.kind = kind;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });
  } catch {
    throw new ApiError(
      'Cannot reach the StoryVerse backend. Is the FastAPI server running on port 8000?',
      0,
      'Start it with: cd backend && source .venv/bin/activate && uvicorn app.main:app --reload'
    );
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let help: string | undefined;
    let kind: string | undefined;
    try {
      const detail = (await response.json())?.detail;
      if (typeof detail === 'string') {
        message = detail;
      } else if (detail && typeof detail === 'object') {
        message = detail.error || message;
        help = detail.help;
        kind = detail.kind;
      }
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(message, response.status, help, kind);
  }

  return (await response.json()) as T;
}

import type {
  AIHealth,
  Branch,
  Chapter,
  Character,
  Decision,
  DecisionResponse,
  Memory,
  PlotThread,
  Relationship,
  Story,
  StoryCreateInput,
  TimelineItem,
  WorldState,
} from '../types';

const BASE = '/api/stories';

export const api = {
  // ---- health ----
  aiHealth: () => request<AIHealth>('/api/health/ai'),

  // ---- stories ----
  listStories: (q?: string, genre?: string) => {
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (genre) params.set('genre', genre);
    const qs = params.toString();
    return request<Story[]>(`${BASE}${qs ? `?${qs}` : ''}`);
  },
  createStory: (payload: StoryCreateInput) =>
    request<Story>(BASE, { method: 'POST', body: JSON.stringify(payload) }),
  getStory: (id: number) => request<Story>(`${BASE}/${id}`),
  updateStory: (id: number, payload: Partial<Story>) =>
    request<Story>(`${BASE}/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteStory: (id: number) => request<{ deleted: boolean }>(`${BASE}/${id}`, { method: 'DELETE' }),

  // ---- generation ----
  startStory: (id: number) => request<Story>(`${BASE}/${id}/start`, { method: 'POST' }),
  continueStory: (id: number) => request<Story>(`${BASE}/${id}/continue`, { method: 'POST' }),
  recordDecision: (id: number, selectedChoice: string, branchName?: string) =>
    request<DecisionResponse>(`${BASE}/${id}/decisions`, {
      method: 'POST',
      body: JSON.stringify({ selected_choice: selectedChoice, branch_name: branchName }),
    }),
  customAction: (id: number, action: string, branchName?: string) =>
    request<DecisionResponse>(`${BASE}/${id}/custom-action`, {
      method: 'POST',
      body: JSON.stringify({ custom_action: action, branch_name: branchName }),
    }),

  // ---- branches ----
  listBranches: (id: number) => request<Branch[]>(`${BASE}/${id}/branches`),
  createBranch: (id: number, branchName: string, divergence?: string) =>
    request<Branch>(`${BASE}/${id}/branches`, {
      method: 'POST',
      body: JSON.stringify({ branch_name: branchName, divergence_description: divergence }),
    }),
  activateBranch: (id: number, branchId: number) =>
    request<Branch>(`${BASE}/${id}/branches/${branchId}/activate`, { method: 'POST' }),

  // ---- chapters & memory ----
  listChapters: (id: number) => request<Chapter[]>(`${BASE}/${id}/chapters`),
  listCharacters: (id: number) => request<Character[]>(`${BASE}/${id}/characters`),
  listMemories: (id: number, memoryType?: string) =>
    request<Memory[]>(`${BASE}/${id}/memories${memoryType ? `?memory_type=${memoryType}` : ''}`),
  getTimeline: (id: number) => request<TimelineItem[]>(`${BASE}/${id}/timeline`),
  getRelationships: (id: number) => request<Relationship[]>(`${BASE}/${id}/relationships`),
  getPlotThreads: (id: number) => request<PlotThread[]>(`${BASE}/${id}/plot-threads`),
  getWorldState: (id: number) => request<WorldState>(`${BASE}/${id}/world-state`),
  getDecisions: (id: number) => request<Decision[]>(`${BASE}/${id}/decisions`),

  exportUrl: (id: number, format: 'txt' | 'pdf') => `${BASE}/${id}/export?format=${format}`,
};
