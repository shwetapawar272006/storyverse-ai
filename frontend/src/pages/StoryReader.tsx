import {
  ArrowLeft, ArrowRight, BookOpen, Brain, ChevronLeft, FileText, GitBranch,
  History, Landmark, ScrollText, Wand2,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import ChoiceCard from '../components/ChoiceCard';
import Generating, { Spinner } from '../components/Generating';
import { api, ApiError } from '../services/api';
import { streamContinuation } from '../services/realtime';
import type { Choice, DecisionResponse, Story } from '../types';

interface LocationState {
  autostart?: boolean;
}

export default function StoryReader() {
  const { id } = useParams<{ id: string }>();
  const storyId = Number(id);
  const location = useLocation();
  const navigate = useNavigate();

  const [story, setStory] = useState<Story | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [genLabel, setGenLabel] = useState('Writing your chapter…');
  const [error, setError] = useState<ApiError | null>(null);
  const [chapterIndex, setChapterIndex] = useState<number | null>(null); // null = latest
  const [customAction, setCustomAction] = useState('');
  const [savedFlash, setSavedFlash] = useState(false);
  const [showSummary, setShowSummary] = useState(true);
  const [streamStatus, setStreamStatus] = useState('');
  const [streamed, setStreamed] = useState('');
  const [useFallback, setUseFallback] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getStory(storyId);
      setStory(data);
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
    } finally {
      setLoading(false);
    }
  };

  // Initial load (+ optional autostart right after creation)
  useEffect(() => {
    let cancelled = false;
    const boot = async () => {
      setLoading(true);
      setError(null);
      try {
        let data = await api.getStory(storyId);
        const autostart = (location.state as LocationState | null)?.autostart;
        if (autostart && data.current_chapter_number === 0) {
          setGenerating(true);
          setGenLabel('Writing your opening chapter…');
          try {
            data = await api.startStory(storyId);
          } finally {
            setGenerating(false);
          }
        }
        if (!cancelled) setStory(data);
      } catch (e) {
        if (!cancelled) setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
      } finally {
        if (!cancelled) {
          setLoading(false);
          setGenerating(false);
        }
      }
    };
    void boot();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storyId]);

  const chapters = story?.chapters ?? [];
  const latest = chapters.length > 0 ? chapters[chapters.length - 1] : null;
  const viewed = chapterIndex === null ? latest : (chapters[chapterIndex] ?? latest);
  const isLatestView = chapterIndex === null || chapterIndex === chapters.length - 1;
  const choices: Choice[] = isLatestView ? (latest?.choices ?? []) : [];

  const activeBranch = useMemo(
    () => story?.branches?.find((b) => b.id === story.current_branch_id),
    [story]
  );

  const flashSaved = () => {
    setSavedFlash(true);
    window.setTimeout(() => setSavedFlash(false), 2200);
  };

  const finishContinuation = async () => {
    await load();
    setChapterIndex(null);
    setCustomAction('');
    setStreamed('');
    setStreamStatus('');
    flashSaved();
  };

  const restFallback = async (payload: { selected_choice?: string; custom_action?: string }) => {
    try {
      if (payload.custom_action) await api.customAction(storyId, payload.custom_action);
      else await api.recordDecision(storyId, payload.selected_choice ?? '');
      await finishContinuation();
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
    } finally {
      setGenerating(false);
    }
  };

  /** Realtime path: stream the chapter over WebSocket; auto-fall back to REST. */
  const runContinuation = (payload: { selected_choice?: string; custom_action?: string }) => {
    setGenerating(true);
    setGenLabel('The agent is remembering, planning and writing…');
    setError(null);
    setStreamed('');
    if (useFallback) {
      setStreamStatus('REST mode');
      void restFallback(payload);
      return;
    }
    setStreamStatus('Connecting to the realtime agent…');
    let cancelFn: (() => void) | null = null;
    cancelFn = streamContinuation(storyId, payload, {
      onStatus: (_step, msg) => setStreamStatus(msg),
      onToken: (text) => setStreamed((t) => (t ? t + text : text)),
      onDone: () => {
        cancelFn?.();
        void finishContinuation().finally(() => setGenerating(false));
      },
      onError: (msg) => {
        cancelFn?.();
        setUseFallback(true);
        setStreamStatus('');
        setGenLabel(msg + ' — using REST');
        void restFallback(payload);
      },
    });
  };

  const choose = (choice: Choice) => {
    runContinuation({ selected_choice: choice.label });
  };

  const submitCustom = () => {
    if (customAction.trim().length < 3) return;
    runContinuation({ custom_action: customAction.trim() });
  };

  const continueStory = async () => {
    setGenerating(true);
    setGenLabel('Continuing the story…');
    setError(null);
    try {
      await api.continueStory(storyId);
      await load();
      setChapterIndex(null);
      flashSaved();
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
    } finally {
      setGenerating(false);
    }
  };

  if (loading || !story) {
    return (
      <div className="flex items-center justify-center gap-3 py-24 text-parchment/60">
        {loading ? <Spinner /> : <ScrollText className="h-5 w-5" />}
        <span>{loading ? 'Opening your story…' : error?.message ?? 'Story not found.'}</span>
        {!loading && (
          <Link to="/library" className="btn-ghost ml-3 !py-1.5 !text-xs">Back to Library</Link>
        )}
      </div>
    );
  }

  return (
    <div className="animate-fadeIn">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          {activeBranch && (
            <p className="mb-1 flex items-center gap-1.5 text-xs uppercase tracking-wider text-violet-300">
              <GitBranch className="h-3.5 w-3.5" /> Branch: {activeBranch.branch_name}
            </p>
          )}
          <h1 className="font-display text-3xl font-semibold sm:text-4xl">{story.title}</h1>
          <p className="mt-1 text-sm text-parchment/50">
            {story.genre} · Chapter {latest?.chapter_number ?? 0}
            {story.status === 'draft' && ' · not started yet'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded-full px-3 py-1 text-xs transition ${
              savedFlash ? 'bg-emerald-500/20 text-emerald-300' : 'bg-white/5 text-parchment/50'
            }`}
          >
            {savedFlash ? '✓ Saved to memory' : 'Auto-saved'}
          </span>
          <Link to={`/story/${storyId}/memory`} className="btn-ghost !py-2 !text-xs">
            <Brain className="h-4 w-4" /> Memory Explorer
          </Link>
          <Link to={`/story/${storyId}/branches`} className="btn-ghost !py-2 !text-xs">
            <GitBranch className="h-4 w-4" /> Branches
          </Link>
          <a href={api.exportUrl(storyId, 'txt')} className="btn-ghost !py-2 !text-xs" title="Export as text">
            <FileText className="h-4 w-4" /> TXT
          </a>
          <a href={api.exportUrl(storyId, 'pdf')} className="btn-ghost !py-2 !text-xs" title="Export as PDF">
            PDF
          </a>
        </div>
      </div>

      {error && (
        <div className="mt-6 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          <p className="font-display font-semibold">{error.message}</p>
          {error.help && <p className="mt-1 text-xs text-rose-200/70">{error.help}</p>}
          <div className="mt-3 flex gap-2">
            <button type="button" className="btn-ghost !px-4 !py-1.5 !text-xs" onClick={() => void load()}>
              Reload story
            </button>
            <Link to="/library" className="btn-ghost !px-4 !py-1.5 !text-xs">Library</Link>
          </div>
        </div>
      )}

      {generating ? (
        <div className="mt-8 space-y-4">
          <Generating label={streamStatus || genLabel} />
          {streamed && (
            <article className="card-surface p-6 sm:p-10">
              <p className="text-xs uppercase tracking-[0.25em] text-gold-400/80">Live writing — streamed from the agent</p>
              <div className="story-prose mt-4">
                <p>{streamed}</p>
              </div>
            </article>
          )}
        </div>
      ) : (
        <>
          {/* Not started yet */}
          {latest === null ? (
            <div className="card-surface mt-8 p-10 text-center">
              <BookOpen className="mx-auto h-10 w-10 text-gold-400" />
              <h2 className="mt-4 font-display text-xl font-semibold">Begin this story</h2>
              <p className="mx-auto mt-2 max-w-md text-sm text-parchment/60">
                The agent will generate the opening chapter and remember every character and event it creates.
              </p>
              <button type="button" className="btn-gold mt-6" onClick={() => void choose({ label: 'Begin the story' })}>
                <Wand2 className="h-5 w-5" /> Generate opening chapter
              </button>
            </div>
          ) : (
            <>
              {/* Summary panel */}
              {showSummary && story.overall_summary && (
                <div className="card-surface mt-6 p-5">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-sm font-semibold uppercase tracking-wider text-gold-400/90">
                      Story so far
                    </h2>
                    <button type="button" className="text-xs text-parchment/50 hover:text-parchment" onClick={() => setShowSummary(false)}>
                      hide
                    </button>
                  </div>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-parchment/75">
                    {story.overall_summary}
                  </p>
                  {viewed?.summary && isLatestView && (
                    <p className="mt-3 border-t border-white/10 pt-3 text-xs italic text-parchment/50">
                      Last chapter: {viewed.summary}
                    </p>
                  )}
                </div>
              )}

              {/* Chapter text */}
              <article className="card-surface mt-6 p-6 sm:p-10">
                <div className="flex items-center justify-between">
                  <p className="text-xs uppercase tracking-[0.25em] text-gold-400/80">
                    Chapter {viewed?.chapter_number}
                  </p>
                  <div className="flex items-center gap-1">
                    <button
                      type="button" title="Previous chapter" disabled={chapters.length < 2}
                      className="rounded-lg p-1.5 text-parchment/50 transition hover:bg-white/10 hover:text-parchment disabled:opacity-30"
                      onClick={() => setChapterIndex((i) => {
                        const cur = i === null ? chapters.length - 1 : i;
                        return Math.max(0, cur - 1);
                      })}
                    >
                      <ChevronLeft className="h-4 w-4" />
                    </button>
                    <span className="min-w-16 text-center text-xs text-parchment/40">
                      {chapters.findIndex((c) => c.id === viewed?.id) + 1} / {chapters.length}
                    </span>
                    <button
                      type="button" title="Next chapter"
                      disabled={chapters.length < 2 || (chapterIndex !== null && chapterIndex >= chapters.length - 1)}
                      className="rounded-lg p-1.5 text-parchment/50 transition hover:bg-white/10 hover:text-parchment disabled:opacity-30"
                      onClick={() => setChapterIndex((i) => {
                        const cur = i === null ? chapters.length - 1 : i;
                        return Math.min(chapters.length - 1, cur + 1);
                      })}
                    >
                      <ChevronLeft className="h-4 w-4 rotate-180" />
                    </button>
                  </div>
                </div>
                <h2 className="mt-2 font-display text-2xl font-semibold text-parchment">
                  {viewed?.title}
                </h2>
                <div className="story-prose mt-6 space-y-5">
                  {(viewed?.content ?? '').split('\n').filter((p) => p.trim()).map((p, i) => (
                    <p key={i}>{p}</p>
                  ))}
                </div>
                {viewed?.important_events && viewed.important_events.length > 0 && (
                  <div className="mt-8 border-t border-white/10 pt-4">
                    <p className="text-xs font-semibold uppercase tracking-wider text-parchment/40">Key events</p>
                    <ul className="mt-2 space-y-1 text-sm text-parchment/60">
                      {viewed.important_events.map((e, i) => <li key={i}>• {e}</li>)}
                    </ul>
                  </div>
                )}
              </article>

              {/* Choices */}
              {isLatestView && (
                <section className="mt-8">
                  <h3 className="flex items-center gap-2 font-display text-xl font-semibold">
                    <History className="h-5 w-5 text-gold-400" /> What will you do?
                  </h3>
                  <div className="mt-4 grid gap-3 md:grid-cols-2">
                    {choices.map((c, i) => (
                      <ChoiceCard key={`${c.label}-${i}`} choice={c} index={i} onSelect={choose} />
                    ))}
                  </div>

                  {/* Custom action */}
                  <div className="card-surface mt-5 p-5">
                    <label htmlFor="custom" className="label-text">
                      Or write your own action — the agent will follow it
                    </label>
                    <div className="flex flex-col gap-3 sm:flex-row">
                      <input
                        id="custom"
                        className="input-field"
                        placeholder="e.g. Secretly follow Finch down the hidden stair…"
                        value={customAction}
                        onChange={(e) => setCustomAction(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' && customAction.trim().length >= 3) void submitCustom();
                        }}
                      />
                      <button
                        type="button" className="btn-gold shrink-0" disabled={customAction.trim().length < 3}
                        onClick={() => void submitCustom()}
                      >
                        <Wand2 className="h-4 w-4" /> Act
                      </button>
                    </div>
                    <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-white/10 pt-4">
                      <button type="button" className="btn-ghost !py-2 !text-xs" onClick={() => void continueStory()}>
                        <ArrowRight className="h-4 w-4" /> Continue Story
                      </button>
                      <button
                        type="button" className="btn-ghost !py-2 !text-xs"
                        onClick={() => navigate(`/story/${storyId}/branches`)}
                      >
                        <GitBranch className="h-4 w-4" /> Explore an alternate branch
                      </button>
                    </div>
                  </div>
                </section>
              )}

              {/* Chapter navigation list */}
              {chapters.length > 1 && (
                <section className="mt-10">
                  <h3 className="font-display text-lg font-semibold">Chapters</h3>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {chapters.map((c, idx) => (
                      <button
                        key={c.id} type="button"
                        onClick={() => setChapterIndex(idx === chapters.length - 1 ? null : idx)}
                        className={`rounded-lg border px-3 py-1.5 text-xs transition ${
                          c.id === viewed?.id
                            ? 'border-gold-500/60 bg-gold-500/15 text-gold-300'
                            : 'border-white/15 text-parchment/60 hover:border-white/30'
                        }`}
                      >
                        Ch.{c.chapter_number} {c.title}
                      </button>
                    ))}
                  </div>
                </section>
              )}
            </>
          )}
        </>
      )}

      <div className="mt-10 flex items-center justify-between text-sm text-parchment/40">
        <Link to="/library" className="flex items-center gap-1 hover:text-parchment">
          <ArrowLeft className="h-4 w-4" /> Library
        </Link>
        <Link to="/create" className="flex items-center gap-1 hover:text-parchment">
          <Landmark className="h-4 w-4" /> New story
        </Link>
      </div>
    </div>
  );
}
