import { Sparkles } from 'lucide-react';
import { FormEvent, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Spinner } from '../components/Generating';
import { api, ApiError } from '../services/api';
import { GENRES, StoryCreateInput } from '../types';

type FormState = {
  title: string;
  theme: string;
  genre: string;
  tone: string;
  writing_style: string;
  protagonist_description: string;
  supporting_characters: string;
  world_description: string;
  chapter_length: string;
};

const initialForm: FormState = {
  title: '',
  theme: '',
  genre: 'Fantasy',
  tone: 'Mysterious and hopeful',
  writing_style: 'Vivid third-person',
  protagonist_description: '',
  supporting_characters: '',
  world_description: '',
  chapter_length: 'medium',
};

const toneOptions = [
  'Mysterious and hopeful', 'Dark and suspenseful', 'Light-hearted and whimsical',
  'Epic and heroic', 'Melancholic and poetic', 'Tense and thrilling',
];
const styleOptions = [
  'Vivid third-person', 'Intimate first-person', 'Classic literary', 'Fast-paced cinematic',
];
const lengthOptions = [
  { value: 'short', label: 'Short (quick read)' },
  { value: 'medium', label: 'Medium' },
  { value: 'long', label: 'Long (deep dive)' },
];

export default function CreateStory() {
  const navigate = useNavigate();
  const [form, setForm] = useState(initialForm);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState<ApiError | null>(null);

  const set = (key: keyof FormState, value: string) => {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: '' }));
  };

  const validate = (): boolean => {
    const e: Record<string, string> = {};
    if (!form.title.trim()) e.title = 'Give your story a title.';
    else if (form.title.length > 200) e.title = 'Title must be 200 characters or fewer.';
    if (!form.theme.trim()) e.theme = 'Describe the theme — even one sentence helps the AI.';
    else if (form.theme.trim().length < 3) e.theme = 'Theme needs at least 3 characters.';
    else if (form.theme.length > 2000) e.theme = 'Theme must be 2000 characters or fewer.';
    if (form.protagonist_description.length > 2000) e.protagonist_description = 'Max 2000 characters.';
    if (form.supporting_characters.length > 2000) e.supporting_characters = 'Max 2000 characters.';
    if (form.world_description.length > 2000) e.world_description = 'Max 2000 characters.';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const onSubmit = async (ev: FormEvent) => {
    ev.preventDefault();
    setApiError(null);
    if (!validate()) return;
    setSubmitting(true);
    try {
      const story = await api.createStory(form);
      // Navigate to the reader, which auto-generates the opening chapter.
      navigate(`/story/${story.id}`, { state: { autostart: true } });
    } catch (err) {
      setApiError(err instanceof ApiError ? err : new ApiError(String(err), 500));
      setSubmitting(false);
    }
  };

  const err = (key: string) =>
    errors[key] ? <p className="mt-1 text-xs text-rose-300">{errors[key]}</p> : null;

  return (
    <div className="mx-auto max-w-3xl animate-fadeIn">
      <h1 className="font-display text-3xl font-semibold">Create Your Story</h1>
      <p className="mt-2 text-parchment/60">
        Set the stage. The agent will write the opening chapter, remember every character it meets,
        and let your choices drive everything that follows.
      </p>

      <form onSubmit={onSubmit} noValidate className="card-surface mt-8 space-y-5 p-6 sm:p-8">
        <div>
          <label className="label-text" htmlFor="title">Story title *</label>
          <input id="title" className="input-field" placeholder="The Unfinished Atlas"
            value={form.title} onChange={(e) => set('title', e.target.value)} />
          {err('title')}
        </div>

        <div>
          <label className="label-text" htmlFor="theme">Theme or story idea *</label>
          <textarea id="theme" rows={3} className="input-field"
            placeholder="A cartographer inherits an atlas that maps places that shouldn't exist — and someone wants it badly."
            value={form.theme} onChange={(e) => set('theme', e.target.value)} />
          {err('theme')}
        </div>

        <div>
          <label className="label-text">Genre *</label>
          <div className="flex flex-wrap gap-2">
            {GENRES.map((g) => (
              <button
                key={g} type="button" onClick={() => set('genre', g)}
                className={`rounded-full border px-3.5 py-1.5 text-sm transition ${
                  form.genre === g
                    ? 'border-gold-500/70 bg-gold-500/15 text-gold-300'
                    : 'border-white/15 text-parchment/70 hover:border-white/30'
                }`}
              >
                {g}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-3">
          <div>
            <label className="label-text" htmlFor="tone">Tone</label>
            <select id="tone" className="input-field" value={form.tone} onChange={(e) => set('tone', e.target.value)}>
              {toneOptions.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="label-text" htmlFor="style">Writing style</label>
            <select id="style" className="input-field" value={form.writing_style} onChange={(e) => set('writing_style', e.target.value)}>
              {styleOptions.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="label-text" htmlFor="length">Chapter length</label>
            <select id="length" className="input-field" value={form.chapter_length} onChange={(e) => set('chapter_length', e.target.value)}>
              {lengthOptions.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
            </select>
          </div>
        </div>

        <div>
          <label className="label-text" htmlFor="protagonist">Protagonist description <span className="text-parchment/40">(optional)</span></label>
          <input id="protagonist" className="input-field"
            placeholder="Elara Voss — a stubborn apprentice cartographer with a silver compass ring"
            value={form.protagonist_description} onChange={(e) => set('protagonist_description', e.target.value)} />
          {err('protagonist_description')}
        </div>

        <div>
          <label className="label-text" htmlFor="supporting">Supporting characters <span className="text-parchment/40">(optional)</span></label>
          <input id="supporting" className="input-field"
            placeholder="Tobin Grey, a nervous archivist; Professor Finch, a charming liar"
            value={form.supporting_characters} onChange={(e) => set('supporting_characters', e.target.value)} />
          {err('supporting_characters')}
        </div>

        <div>
          <label className="label-text" htmlFor="world">World-building instructions <span className="text-parchment/40">(optional)</span></label>
          <textarea id="world" rows={2} className="input-field"
            placeholder="A fog-covered harbour city where maps are magic and the Guild burns forbidden charts."
            value={form.world_description} onChange={(e) => set('world_description', e.target.value)} />
          {err('world_description')}
        </div>

        {apiError && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
            {apiError.message}
            {apiError.help && <p className="mt-1 text-xs text-rose-200/70">{apiError.help}</p>}
          </div>
        )}

        <button type="submit" disabled={submitting} className="btn-gold w-full !py-3 !text-base">
          {submitting ? (<><Spinner className="h-5 w-5" /> Creating…</>) : (<><Sparkles className="h-5 w-5" /> Create & generate opening chapter</>)}
        </button>
        <p className="text-center text-xs text-parchment/40">
          The AI writes the first chapter right after this — it usually takes 10–40 seconds.
        </p>
      </form>
    </div>
  );
}
