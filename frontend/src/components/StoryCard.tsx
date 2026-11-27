import { BookText, Download, FileText, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import type { Story } from '../types';

interface Props {
  story: Story;
  onDeleted: (id: number) => void;
}

export default function StoryCard({ story, onDeleted }: Props) {
  const updated = story.updated_at ? new Date(story.updated_at).toLocaleDateString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric',
  }) : '—';

  return (
    <div className="card-surface flex flex-col p-5 transition hover:border-gold-500/40">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            to={`/story/${story.id}`}
            className="block truncate font-display text-lg font-semibold text-parchment hover:text-gold-300"
          >
            {story.title}
          </Link>
          <p className="mt-0.5 text-xs uppercase tracking-wider text-gold-400/80">{story.genre}</p>
        </div>
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
            story.status === 'ongoing'
              ? 'bg-emerald-500/15 text-emerald-300'
              : story.status === 'completed'
                ? 'bg-sky-500/15 text-sky-300'
                : 'bg-white/10 text-parchment/60'
          }`}
        >
          {story.status}
        </span>
      </div>

      <p className="mt-3 line-clamp-2 flex-1 text-sm text-parchment/60">{story.theme}</p>

      <div className="mt-4 flex items-center gap-4 text-xs text-parchment/50">
        <span className="flex items-center gap-1">
          <BookText className="h-3.5 w-3.5" /> Ch. {story.current_chapter_number || 0}
        </span>
        <span>Updated {updated}</span>
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-white/10 pt-3">
        <Link
          to={`/story/${story.id}`}
          className="btn-ghost !px-4 !py-1.5 !text-xs"
        >
          Continue reading
        </Link>
        <div className="flex items-center gap-1">
          <a
            href={api.exportUrl(story.id, 'txt')}
            title="Export as text"
            className="rounded-lg p-2 text-parchment/50 transition hover:bg-white/10 hover:text-gold-300"
          >
            <FileText className="h-4 w-4" />
          </a>
          <a
            href={api.exportUrl(story.id, 'pdf')}
            title="Export as PDF"
            className="rounded-lg p-2 text-parchment/50 transition hover:bg-white/10 hover:text-gold-300"
          >
            <Download className="h-4 w-4" />
          </a>
          <button
            type="button"
            title="Delete story"
            onClick={() => {
              if (window.confirm(`Delete “${story.title}” and all its chapters, memories and branches? This cannot be undone.`)) {
                onDeleted(story.id);
              }
            }}
            className="rounded-lg p-2 text-parchment/50 transition hover:bg-rose-500/15 hover:text-rose-300"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
