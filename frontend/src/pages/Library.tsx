import { BookOpen, Search, Wand2 } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Spinner } from '../components/Generating';
import StoryCard from '../components/StoryCard';
import { useAsync } from '../hooks/useStories';
import { api, ApiError } from '../services/api';
import { GENRES } from '../types';

export default function Library() {
  const [query, setQuery] = useState('');
  const [genre, setGenre] = useState('');

  const { data: stories, loading, error, reload } = useAsync(
    () => api.listStories(undefined, genre || undefined),
    [genre]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (stories ?? []).filter(
      (s) => !q || s.title.toLowerCase().includes(q) || s.theme.toLowerCase().includes(q)
    );
  }, [stories, query]);

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-3 py-24 text-parchment/60">
        <Spinner /> <span>Loading your library…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card-surface mt-10 p-8 text-center">
        <p className="font-display text-lg text-rose-300">{error.message}</p>
        {error.help && <p className="mt-2 text-sm text-parchment/60">{error.help}</p>}
        <button type="button" className="btn-ghost mt-5" onClick={() => void reload()}>Try again</button>
      </div>
    );
  }

  return (
    <div className="animate-fadeIn">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-semibold">Story Library</h1>
          <p className="mt-1 text-sm text-parchment/50">
            {filtered.length} {filtered.length === 1 ? 'story' : 'stories'} · everything is saved locally and survives restarts
          </p>
        </div>
        <Link to="/create" className="btn-gold !py-2 !text-sm">
          <Wand2 className="h-4 w-4" /> New story
        </Link>
      </div>

      {/* Search + filter */}
      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-parchment/40" />
          <input
            className="input-field !pl-10"
            placeholder="Search titles and themes…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setGenre('')}
            className={`rounded-full border px-3 py-1.5 text-xs transition ${
              genre === '' ? 'border-gold-500/70 bg-gold-500/15 text-gold-300' : 'border-white/15 text-parchment/60'
            }`}
          >
            All genres
          </button>
          {GENRES.map((g) => (
            <button
              key={g} type="button" onClick={() => setGenre(g)}
              className={`rounded-full border px-3 py-1.5 text-xs transition ${
                genre === g ? 'border-gold-500/70 bg-gold-500/15 text-gold-300' : 'border-white/15 text-parchment/60 hover:border-white/30'
              }`}
            >
              {g}
            </button>
          ))}
        </div>
      </div>

      {/* Grid */}
      {filtered.length === 0 ? (
        <div className="card-surface mt-10 p-12 text-center">
          <BookOpen className="mx-auto h-10 w-10 text-parchment/30" />
          <h2 className="mt-4 font-display text-xl font-semibold">
            {stories && stories.length > 0 ? 'No stories match your search' : 'Your library is empty'}
          </h2>
          <p className="mx-auto mt-2 max-w-sm text-sm text-parchment/55">
            {stories && stories.length > 0
              ? 'Try a different search term or genre filter.'
              : 'Create your first story and the AI will write its opening chapter in under a minute.'}
          </p>
          <Link to="/create" className="btn-gold mt-6">
            <Wand2 className="h-5 w-5" /> Create Your Story
          </Link>
        </div>
      ) : (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((s) => (
            <StoryCard
              key={s.id}
              story={s}
              onDeleted={(id) => {
                void api.deleteStory(id).then(() => reload());
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
