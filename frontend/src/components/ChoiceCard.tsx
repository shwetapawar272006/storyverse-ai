import { ChevronRight, GitBranch } from 'lucide-react';
import type { Choice } from '../types';

interface Props {
  choice: Choice;
  index: number;
  disabled?: boolean;
  onSelect: (choice: Choice) => void;
}

const accents = [
  'hover:border-gold-500/60 hover:shadow-glow',
  'hover:border-violet-400/60',
  'hover:border-sky-400/60',
  'hover:border-rose-400/60',
];

export default function ChoiceCard({ choice, index, disabled, onSelect }: Props) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => onSelect(choice)}
      className={`card-surface group w-full p-5 text-left transition duration-200 disabled:cursor-wait disabled:opacity-60 ${
        accents[index % accents.length]
      } hover:-translate-y-0.5`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-display text-base font-semibold text-parchment">
            <span className="mr-2 text-gold-400">{index + 1}.</span>
            {choice.label}
          </p>
          {choice.description && (
            <p className="mt-1.5 text-sm text-parchment/70">{choice.description}</p>
          )}
          {choice.consequence_hint && (
            <p className="mt-2 flex items-start gap-1.5 text-xs italic text-parchment/50">
              <GitBranch className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {choice.consequence_hint}
            </p>
          )}
        </div>
        <ChevronRight className="mt-1 h-5 w-5 shrink-0 text-parchment/30 transition group-hover:translate-x-1 group-hover:text-gold-400" />
      </div>
    </button>
  );
}
