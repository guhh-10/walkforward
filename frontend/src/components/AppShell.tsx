import { useEffect, useState, type ReactNode } from 'react';
import type { PageId } from '../hooks/useHashPage';
import { useT } from '../lib/i18n';
import { ApiStatus } from './ApiStatus';
import { Icon } from './Icon';
import { Sidebar } from './Sidebar';
import { TopbarActions } from './TopbarActions';

interface AppShellProps {
  page: PageId;
  /** Page-specific controls shown on the left of the top bar. */
  toolbar?: ReactNode;
  onAddTransaction: () => void;
  onSearch: (term: string) => void;
  onOpenFilters: () => void;
  children: ReactNode;
}

/** Tracks a CSS media query, defaulting to `false` where `matchMedia` is absent (SSR/tests). */
function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(
    () => typeof window.matchMedia === 'function' && window.matchMedia(query).matches,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia(query);
    const onChange = () => setMatches(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, [query]);
  return matches;
}

export function AppShell({
  page,
  toolbar,
  onAddTransaction,
  onSearch,
  onOpenFilters,
  children,
}: AppShellProps) {
  const t = useT();
  const isMobile = useMediaQuery('(max-width: 900px)');
  const [drawerOpen, setDrawerOpen] = useState(false);

  // The drawer is a mobile affordance only: drop it when the viewport grows.
  const navOpen = isMobile && drawerOpen;
  const closeNav = () => setDrawerOpen(false);

  useEffect(() => {
    if (!navOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDrawerOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [navOpen]);

  return (
    <div className="flex min-h-screen">
      <Sidebar
        active={page}
        onAddTransaction={onAddTransaction}
        isOpen={navOpen}
        isMobile={isMobile}
        onClose={closeNav}
      />
      <div className="ml-[256px] flex min-w-0 flex-1 flex-col max-[900px]:ml-0">
        <header className="sticky top-0 z-20 border-b border-line-soft bg-bg/85 backdrop-blur">
          <div className="mx-auto flex w-full max-w-[1200px] items-center justify-between gap-4 px-8 py-3.5 max-[900px]:px-4 max-[900px]:py-3">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                className="icon-btn min-[901px]:hidden"
                onClick={() => setDrawerOpen(true)}
                aria-label={t('nav.openMenu')}
                aria-controls="app-sidebar"
                aria-expanded={navOpen}
              >
                <Icon name="menu" />
              </button>
              {toolbar}
            </div>
            <div className="flex min-w-0 items-center gap-3">
              <TopbarActions onSearch={onSearch} onOpenFilters={onOpenFilters} />
              <ApiStatus />
            </div>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1200px] px-8 pt-6 pb-12 max-[900px]:px-4 max-[900px]:pt-4 max-[900px]:pb-8">
          {children}
        </main>
      </div>
    </div>
  );
}
