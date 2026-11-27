import { Loader2, Sparkles } from 'lucide-react';

export function Spinner({ className = 'h-5 w-5' }: { className?: string }) {
  return <Loader2 className={`${className} animate-spin`} />;
}

/** Full-panel "the AI is writing" state. */
export default function Generating({ label }: { label: string }) {
  return (
    <div className="card-surface flex flex-col items-center justify-center gap-4 px-6 py-16 text-center">
      <div className="relative">
        <Sparkles className="h-10 w-10 animate-pulse text-gold-400" />
        <span className="absolute inset-0 -m-3 animate-ping rounded-full bg-gold-500/10" />
      </div>
      <p className="font-display text-lg text-parchment">{label}</p>
      <p className="max-w-sm text-sm text-parchment/50">
        The storytelling agent is reading the story's memory, planning the next beats and writing
        your chapter. This can take up to a minute.
      </p>
      <div className="mt-2 h-1.5 w-56 overflow-hidden rounded-full bg-white/10">
        <div className="h-full w-1/2 animate-shimmer rounded-full bg-gradient-to-r from-transparent via-gold-500/70 to-transparent bg-[length:400px_100%]" />
      </div>
    </div>
  );
}
