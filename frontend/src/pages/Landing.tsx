import { ArrowRight, Brain, GitBranch, Sparkles, Wand2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAsync } from '../hooks/useStories';
import { api } from '../services/api';
import type { Story } from '../types';

const features = [
  {
    icon: Wand2,
    title: 'AI Story Generation',
    text: 'A real language model writes rich, atmospheric chapters in your genre, tone and style — then offers meaningful choices at every turn.',
  },
  {
    icon: Brain,
    title: 'Persistent Memory',
    text: 'Characters, secrets, relationships, world rules and past events live in a structured memory system. What happens in chapter 1 shapes chapter 10.',
  },
  {
    icon: GitBranch,
    title: 'Branching Stories',
    text: 'Explore “what if?” without losing your original tale. Alternate branches keep their own chapters, decisions and world state.',
  },
];

export default function Landing() {
  const { data: stories, loading } = useAsync<Story[]>(() => api.listStories(), []);

  const recent = (stories ?? []).filter((s) => s.current_chapter_number > 0).slice(0, 3);

  return (
    <div className="animate-fadeIn">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-white/10 bg-gradient-to-b from-ink-800/60 to-ink-900/30 px-6 py-16 text-center sm:px-12 sm:py-24">
        <div className="pointer-events-none absolute -top-24 left-1/2 h-72 w-[36rem] -translate-x-1/2 rounded-full bg-gold-500/10 blur-3xl" />
        <p className="font-display text-sm uppercase tracking-[0.3em] text-gold-400/90">
          An AI storytelling agent that remembers
        </p>
        <h1 className="mx-auto mt-4 max-w-3xl font-display text-4xl font-semibold leading-tight sm:text-6xl">
          Your Imagination. Your Choices. <span className="text-gold-400">Your Story.</span>
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-parchment/70 sm:text-lg">
          Give StoryVerse AI a theme and watch an autonomous storyteller weave a living narrative —
          introducing characters, remembering every event and decision, and evolving each chapter
          around the choices you make.
        </p>
        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link to="/create" className="btn-gold !px-7 !py-3 !text-base">
            <Sparkles className="h-5 w-5" /> Create Your Story
          </Link>
          <Link to="/library" className="btn-ghost !px-7 !py-3 !text-base">
            Open Library
          </Link>
        </div>
      </section>

      {/* Continue reading */}
      {recent.length > 0 && (
        <section className="mt-12">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-2xl font-semibold">Continue Reading</h2>
            <Link to="/library" className="flex items-center gap-1 text-sm text-gold-300 hover:text-gold-200">
              All stories <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <div className="mt-5 grid gap-4 sm:grid-cols-3">
            {recent.map((s) => (
              <Link
                key={s.id}
                to={`/story/${s.id}`}
                className="card-surface group p-5 transition hover:-translate-y-0.5 hover:border-gold-500/40"
              >
                <p className="text-xs uppercase tracking-wider text-gold-400/80">{s.genre}</p>
                <p className="mt-1.5 truncate font-display text-lg font-semibold">{s.title}</p>
                <p className="mt-2 line-clamp-2 text-sm text-parchment/60">{s.overall_summary || s.theme}</p>
                <p className="mt-3 text-xs text-parchment/40">Chapter {s.current_chapter_number} · Continue →</p>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Features */}
      <section className="mt-14">
        <h2 className="text-center font-display text-2xl font-semibold">An agent, not a chatbot</h2>
        <div className="mt-8 grid gap-5 md:grid-cols-3">
          {features.map(({ icon: Icon, title, text }) => (
            <div key={title} className="card-surface p-6">
              <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gold-500/15 text-gold-400">
                <Icon className="h-6 w-6" />
              </span>
              <h3 className="mt-4 font-display text-lg font-semibold">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-parchment/65">{text}</p>
            </div>
          ))}
        </div>
      </section>

      {loading && <p className="mt-10 text-center text-sm text-parchment/40">Loading your stories…</p>}
    </div>
  );
}
