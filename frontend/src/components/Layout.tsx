import { BookOpen, Library, Sparkles, Wand2 } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { useAIHealth } from '../hooks/useStories';

function DemoBanner() {
  const health = useAIHealth();
  if (!health || !health.demo_mode) return null;
  return (
    <div className="border-b border-gold-500/25 bg-gold-500/10 px-4 py-2 text-center text-sm text-gold-300">
      <strong className="font-display font-semibold">Demonstration Mode</strong> — chapters are
      clearly-labelled sample narrative, not live AI generation.{' '}
      <a
        href="https://platform.openai.com/api-keys"
        target="_blank"
        rel="noreferrer"
        className="underline decoration-gold-500/50 underline-offset-2 hover:text-gold-200"
      >
        Add an API key in backend/.env
      </a>{' '}
      for real AI storytelling.
    </div>
  );
}

export default function Layout({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const navItems = [
    { to: '/', label: 'Home', icon: BookOpen },
    { to: '/create', label: 'Create', icon: Wand2 },
    { to: '/library', label: 'Library', icon: Library },
  ];
  return (
    <div className="flex min-h-screen flex-col">
      <DemoBanner />
      <header className="sticky top-0 z-40 border-b border-white/10 bg-ink-950/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="group flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-gold-400 to-gold-600 shadow-glow">
              <Sparkles className="h-5 w-5 text-ink-950" />
            </span>
            <span className="font-display text-lg font-semibold tracking-wide">
              StoryVerse <span className="text-gold-400">AI</span>
            </span>
          </Link>
          <nav className="flex items-center gap-1 sm:gap-2">
            {navItems.map(({ to, label, icon: Icon }) => {
              const active =
                to === '/' ? location.pathname === '/' : location.pathname.startsWith(to);
              return (
                <Link
                  key={to}
                  to={to}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-2 font-display text-sm transition ${
                    active
                      ? 'bg-white/10 text-gold-300'
                      : 'text-parchment/70 hover:bg-white/5 hover:text-parchment'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span className="hidden sm:inline">{label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">{children}</main>
      <footer className="border-t border-white/10 py-6 text-center text-sm text-parchment/40">
        StoryVerse AI — an autonomous interactive storytelling agent · Built with React, FastAPI &
        persistent memory
      </footer>
    </div>
  );
}
