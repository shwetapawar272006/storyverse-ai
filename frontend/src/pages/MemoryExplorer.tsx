import {
  Brain, Clock, Eye, Landmark, MapPin, ScrollText, Skull, Sparkles, Swords, Users,
} from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Spinner } from '../components/Generating';
import { useAsync } from '../hooks/useStories';
import { api } from '../services/api';
import type { Character, Decision, Memory, PlotThread, Relationship, TimelineItem, WorldState } from '../types';

const memoryTypeLabels: Record<string, string> = {
  working: 'Working memory',
  episodic: 'Episodic memory',
  semantic: 'Semantic memory',
  narrative: 'Narrative memory',
};

const memoryTypeColors: Record<string, string> = {
  working: 'bg-sky-500/15 text-sky-300',
  episodic: 'bg-violet-500/15 text-violet-300',
  semantic: 'bg-emerald-500/15 text-emerald-300',
  narrative: 'bg-gold-500/15 text-gold-300',
};

function Section({ title, icon: Icon, children }: { title: string; icon: React.ElementType; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="flex items-center gap-2 font-display text-xl font-semibold">
        <Icon className="h-5 w-5 text-gold-400" /> {title}
      </h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export default function MemoryExplorer() {
  const { id } = useParams<{ id: string }>();
  const storyId = Number(id);
  const [memoryFilter, setMemoryFilter] = useState<string>('');

  const characters = useAsync<Character[]>(() => api.listCharacters(storyId), [storyId]);
  const memories = useAsync<Memory[]>(() => api.listMemories(storyId), [storyId]);
  const timeline = useAsync<TimelineItem[]>(() => api.getTimeline(storyId), [storyId]);
  const relationships = useAsync<Relationship[]>(() => api.getRelationships(storyId), [storyId]);
  const threads = useAsync<PlotThread[]>(() => api.getPlotThreads(storyId), [storyId]);
  const world = useAsync<WorldState>(() => api.getWorldState(storyId), [storyId]);
  const decisions = useAsync<Decision[]>(() => api.getDecisions(storyId), [storyId]);

  const loading = characters.loading || memories.loading || timeline.loading;

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-3 py-24 text-parchment/60">
        <Spinner /> <span>Exploring the story's memory…</span>
      </div>
    );
  }

  const filteredMemories = (memories.data ?? []).filter(
    (m) => !memoryFilter || m.memory_type === memoryFilter
  );

  return (
    <div className="animate-fadeIn">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-semibold">Memory Explorer</h1>
          <p className="mt-1 text-sm text-parchment/50">
            Everything the agent remembers about this story — characters, events, decisions, world state.
          </p>
        </div>
        <Link to={`/story/${storyId}`} className="btn-ghost !py-2 !text-xs">Back to story</Link>
      </div>

      {/* Characters */}
      <Section title={`Characters (${characters.data?.length ?? 0})`} icon={Users}>
        <div className="grid gap-4 md:grid-cols-2">
          {(characters.data ?? []).map((c) => (
            <div key={c.id} className="card-surface p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-display text-lg font-semibold">{c.name}</h3>
                  <p className="text-xs uppercase tracking-wider text-gold-400/80">{c.role || 'unknown role'}</p>
                </div>
                <span
                  className={`flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs ${
                    c.is_alive ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/15 text-rose-300'
                  }`}
                >
                  {c.is_alive ? 'alive' : (<><Skull className="h-3 w-3" /> deceased</>)}
                </span>
              </div>
              {c.personality && <p className="mt-2 text-sm text-parchment/70">{c.personality}</p>}
              {c.background && <p className="mt-1.5 text-xs leading-relaxed text-parchment/50">{c.background}</p>}
              <div className="mt-3 space-y-1 text-xs text-parchment/55">
                <p className="flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5 text-gold-400/70" /> {c.current_location || 'unknown location'}</p>
                <p className="flex items-center gap-1.5"><Sparkles className="h-3.5 w-3.5 text-gold-400/70" /> {c.current_status || 'status unknown'}</p>
                {c.knowledge_state && (
                  <p className="flex items-start gap-1.5"><Eye className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-400/70" /> {c.knowledge_state}</p>
                )}
                {c.inventory && c.inventory.length > 0 && (
                  <p className="flex items-start gap-1.5"><Landmark className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-400/70" /> Carries: {c.inventory.join(', ')}</p>
                )}
              </div>
              {c.secrets && (
                <p className="mt-3 rounded-lg border border-gold-500/20 bg-gold-500/5 p-2.5 text-xs italic text-gold-300/90">
                  Secret: {c.secrets}
                </p>
              )}
              <p className="mt-3 border-t border-white/10 pt-2 text-[11px] text-parchment/35">
                First seen ch.{c.first_appearance_chapter} · last seen ch.{c.last_appearance_chapter}
              </p>
            </div>
          ))}
          {(characters.data ?? []).length === 0 && (
            <p className="text-sm text-parchment/50">No characters recorded yet — start the story first.</p>
          )}
        </div>
      </Section>

      {/* Relationships */}
      <Section title="Relationships" icon={Users}>
        {(relationships.data ?? []).length === 0 ? (
          <p className="text-sm text-parchment/50">No relationships recorded yet.</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {(relationships.data ?? []).map((r) => (
              <div key={r.id} className="card-surface flex items-center justify-between gap-4 p-4">
                <div>
                  <p className="font-display text-sm font-semibold">
                    {r.source_name} <span className="mx-1 text-gold-400">↔</span> {r.target_name}
                  </p>
                  {r.relationship_history && <p className="mt-1 text-xs text-parchment/55">{r.relationship_history}</p>}
                </div>
                <div className="text-right">
                  <span className="rounded-full bg-violet-500/15 px-2.5 py-0.5 text-xs text-violet-300">{r.relationship_type}</span>
                  <p className="mt-1 text-[11px] text-parchment/40">strength {r.relationship_strength.toFixed(1)}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </Section>

      {/* Timeline */}
      <Section title="Event timeline" icon={Clock}>
        <ol className="relative space-y-4 border-l border-white/15 pl-6">
          {(timeline.data ?? []).map((item) => (
            <li key={`${item.kind}-${item.id}`}>
              <span
                className={`absolute -left-[7px] mt-1.5 h-3 w-3 rounded-full border-2 border-ink-950 ${
                  item.kind === 'decision' ? 'bg-gold-400' : 'bg-violet-400'
                }`}
              />
              <div className="card-surface p-4">
                <p className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-parchment/40">
                  <span className={item.kind === 'decision' ? 'text-gold-300' : 'text-violet-300'}>
                    {item.kind === 'decision' ? 'Reader decision' : (item.event_type || 'event')}
                  </span>
                  {item.importance_score !== undefined && (
                    <span>· importance {item.importance_score.toFixed(1)}</span>
                  )}
                </p>
                <p className="mt-1 text-sm text-parchment/85">
                  {item.kind === 'decision'
                    ? `“${item.selected_choice || item.custom_action}”`
                    : item.description}
                </p>
                {item.interpretation && <p className="mt-1 text-xs italic text-parchment/50">{item.interpretation}</p>}
                {item.consequences && <p className="mt-1 text-xs text-parchment/50">→ {item.consequences}</p>}
                {item.involved_characters && item.involved_characters.length > 0 && (
                  <p className="mt-2 flex flex-wrap gap-1">
                    {item.involved_characters.map((n) => (
                      <span key={n} className="rounded-full bg-white/5 px-2 py-0.5 text-[11px] text-parchment/50">{n}</span>
                    ))}
                  </p>
                )}
              </div>
            </li>
          ))}
          {(timeline.data ?? []).length === 0 && <p className="text-sm text-parchment/50">No events yet.</p>}
        </ol>
      </Section>

      {/* Decisions */}
      <Section title={`Reader decisions (${decisions.data?.length ?? 0})`} icon={Swords}>
        {(decisions.data ?? []).length === 0 ? (
          <p className="text-sm text-parchment/50">No decisions recorded yet.</p>
        ) : (
          <div className="space-y-3">
            {(decisions.data ?? []).map((d) => (
              <div key={d.id} className="card-surface p-4">
                <p className="font-display text-sm font-semibold text-gold-300">
                  “{d.selected_choice || d.custom_action}”
                </p>
                {d.interpretation && <p className="mt-1 text-sm text-parchment/70">{d.interpretation}</p>}
                {d.consequences && <p className="mt-1 text-xs text-parchment/50">→ {d.consequences}</p>}
              </div>
            ))}
          </div>
        )}
      </Section>

      {/* Memories */}
      <Section title="Memory store" icon={Brain}>
        <div className="mb-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setMemoryFilter('')}
            className={`rounded-full border px-3 py-1 text-xs transition ${
              memoryFilter === '' ? 'border-gold-500/70 bg-gold-500/15 text-gold-300' : 'border-white/15 text-parchment/60'
            }`}
          >
            All
          </button>
          {Object.keys(memoryTypeLabels).map((t) => (
            <button
              key={t} type="button" onClick={() => setMemoryFilter(t)}
              className={`rounded-full border px-3 py-1 text-xs transition ${
                memoryFilter === t ? 'border-gold-500/70 bg-gold-500/15 text-gold-300' : 'border-white/15 text-parchment/60'
              }`}
            >
              {memoryTypeLabels[t]}
            </button>
          ))}
        </div>
        <div className="space-y-2.5">
          {filteredMemories.map((m) => (
            <div key={m.id} className="card-surface flex items-start gap-3 p-3.5">
              <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] ${memoryTypeColors[m.memory_type] ?? 'bg-white/10'}`}>
                {memoryTypeLabels[m.memory_type] ?? m.memory_type}
              </span>
              <p className="text-sm text-parchment/75">{m.memory_text}</p>
              <span className="ml-auto shrink-0 text-[11px] text-parchment/35">ch.{m.valid_from_chapter}</span>
            </div>
          ))}
          {filteredMemories.length === 0 && <p className="text-sm text-parchment/50">No memories in this category yet.</p>}
        </div>
      </Section>

      {/* Plot threads */}
      <Section title="Plot threads" icon={ScrollText}>
        <div className="grid gap-3 md:grid-cols-2">
          {(threads.data ?? []).map((t) => (
            <div key={t.id} className="card-surface p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-display text-sm font-semibold">{t.title}</h3>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] ${
                    t.status === 'open' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-white/10 text-parchment/50'
                  }`}
                >
                  {t.status}
                </span>
              </div>
              {t.description && <p className="mt-1.5 text-xs text-parchment/60">{t.description}</p>}
              {t.expected_payoff && <p className="mt-1 text-xs italic text-parchment/45">Payoff: {t.expected_payoff}</p>}
              {t.clues && t.clues.length > 0 && (
                <ul className="mt-2 space-y-0.5 text-[11px] text-gold-300/80">
                  {t.clues.map((c, i) => <li key={i}>🔎 {c}</li>)}
                </ul>
              )}
              <p className="mt-2 text-[11px] text-parchment/35">Open since chapter {t.introduced_chapter}</p>
            </div>
          ))}
          {(threads.data ?? []).length === 0 && <p className="text-sm text-parchment/50">No plot threads yet.</p>}
        </div>
      </Section>

      {/* World state */}
      <Section title="World state" icon={Landmark}>
        {world.data ? (
          <div className="grid gap-4 md:grid-cols-2">
            <div className="card-surface p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-gold-400/80">World facts</h3>
              <ul className="mt-2 space-y-1 text-sm text-parchment/70">
                {(world.data.world_facts ?? []).map((f, i) => <li key={i}>• {f}</li>)}
                {(world.data.world_facts ?? []).length === 0 && <li className="text-parchment/40">none recorded</li>}
              </ul>
            </div>
            <div className="card-surface p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-gold-400/80">Locations</h3>
              <ul className="mt-2 space-y-1 text-sm text-parchment/70">
                {(world.data.locations ?? []).map((l) => (
                  <li key={l.name}>• <span className="font-medium">{l.name}</span>{l.description ? ` — ${l.description}` : ''}</li>
                ))}
                {(world.data.locations ?? []).length === 0 && <li className="text-parchment/40">none recorded</li>}
              </ul>
            </div>
            <div className="card-surface p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-gold-400/80">Current conditions</h3>
              <p className="mt-2 text-sm text-parchment/70">{world.data.current_conditions || '—'}</p>
              <h3 className="mt-4 text-xs font-semibold uppercase tracking-wider text-gold-400/80">Active conflicts</h3>
              <ul className="mt-2 space-y-1 text-sm text-parchment/70">
                {(world.data.active_conflicts ?? []).map((c, i) => <li key={i}>• {c}</li>)}
                {(world.data.active_conflicts ?? []).length === 0 && <li className="text-parchment/40">none</li>}
              </ul>
            </div>
            <div className="card-surface p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-gold-400/80">Factions</h3>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(world.data.factions ?? []).map((f) => (
                  <span key={f} className="rounded-full bg-white/5 px-2.5 py-0.5 text-xs text-parchment/60">{f}</span>
                ))}
                {(world.data.factions ?? []).length === 0 && <span className="text-sm text-parchment/40">none recorded</span>}
              </div>
            </div>
          </div>
        ) : (
          <p className="text-sm text-parchment/50">World state not recorded yet.</p>
        )}
      </Section>
    </div>
  );
}
