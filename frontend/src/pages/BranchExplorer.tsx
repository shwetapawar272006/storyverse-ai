import { CheckCircle2, GitBranch, Plus } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Spinner } from '../components/Generating';
import { useAsync } from '../hooks/useStories';
import { api, ApiError } from '../services/api';
import type { Branch, Story } from '../types';

export default function BranchExplorer() {
  const { id } = useParams<{ id: string }>();
  const storyId = Number(id);
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [divergence, setDivergence] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const branches = useAsync<Branch[]>(() => api.listBranches(storyId), [storyId]);
  const story = useAsync<Story>(() => api.getStory(storyId), [storyId]);

  const create = async () => {
    if (name.trim().length < 1) return;
    setCreating(true);
    setError(null);
    try {
      await api.createBranch(storyId, name.trim(), divergence.trim() || undefined);
      setName('');
      setDivergence('');
      await branches.reload();
      await story.reload();
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
    } finally {
      setCreating(false);
    }
  };

  const activate = async (branchId: number) => {
    setError(null);
    try {
      await api.activateBranch(storyId, branchId);
      await branches.reload();
      await story.reload();
      navigate(`/story/${storyId}`);
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
    }
  };

  if (branches.loading) {
    return (
      <div className="flex items-center justify-center gap-3 py-24 text-parchment/60">
        <Spinner /> <span>Loading branches…</span>
      </div>
    );
  }

  const activeBranchId = story.data?.current_branch_id;

  return (
    <div className="mx-auto max-w-4xl animate-fadeIn">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-semibold">Branch Explorer</h1>
          <p className="mt-1 text-sm text-parchment/50">
            Alternate timelines for “{story.data?.title ?? '…'}”. The original storyline is always preserved.
          </p>
        </div>
        <Link to={`/story/${storyId}`} className="btn-ghost !py-2 !text-xs">Back to story</Link>
      </div>

      {error && (
        <div className="mt-6 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error.message}
        </div>
      )}

      {/* Branch list */}
      <div className="mt-8 space-y-4">
        {(branches.data ?? []).map((b) => (
          <div
            key={b.id}
            className={`card-surface p-5 ${b.id === activeBranchId ? 'border-gold-500/50 shadow-glow' : ''}`}
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="flex items-center gap-2 font-display text-lg font-semibold">
                  <GitBranch className={`h-4 w-4 ${b.id === activeBranchId ? 'text-gold-400' : 'text-parchment/40'}`} />
                  {b.branch_name}
                </h2>
                <p className="mt-1 text-sm text-parchment/60">{b.divergence_description}</p>
                {b.branch_summary && <p className="mt-1 text-xs italic text-parchment/45">{b.branch_summary}</p>}
                <p className="mt-2 text-[11px] text-parchment/35">
                  {b.chapter_count ?? 0} chapter{(b.chapter_count ?? 0) === 1 ? '' : 's'} ·
                  {b.parent_branch_id ? ` branched from branch #${b.parent_branch_id}` : ' main storyline'}
                </p>
              </div>
              {b.id === activeBranchId ? (
                <span className="flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-3 py-1 text-xs text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Active branch
                </span>
              ) : (
                <button type="button" className="btn-ghost !py-1.5 !text-xs" onClick={() => void activate(b.id)}>
                  Switch to this branch
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Create new branch */}
      <div className="card-surface mt-8 p-6">
        <h2 className="flex items-center gap-2 font-display text-lg font-semibold">
          <Plus className="h-5 w-5 text-gold-400" /> Create an alternate branch
        </h2>
        <p className="mt-1 text-sm text-parchment/55">
          A branch snapshots the story at its divergence point. New chapters, decisions and memories
          attach to the branch — the original timeline stays untouched.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text" htmlFor="bname">Branch name *</label>
            <input
              id="bname" className="input-field" placeholder="What if she ran?"
              value={name} onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div>
            <label className="label-text" htmlFor="bdiv">Divergence description</label>
            <input
              id="bdiv" className="input-field" placeholder="Elara flees the archives instead of trusting Finch."
              value={divergence} onChange={(e) => setDivergence(e.target.value)}
            />
          </div>
        </div>
        <button
          type="button" className="btn-gold mt-5" disabled={creating || name.trim().length < 1}
          onClick={() => void create()}
        >
          {creating ? (<><Spinner className="h-4 w-4" /> Creating…</>) : 'Create branch & make it active'}
        </button>
      </div>
    </div>
  );
}
