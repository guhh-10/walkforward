import { useState } from 'react';
import { useReviewCount } from '../hooks/useTransactions';
import { useT } from '../lib/i18n';
import { Icon } from './Icon';

interface TopbarActionsProps {
  /** Runs when a search is submitted from the top bar. */
  onSearch: (term: string) => void;
  /** Jumps to the ledger and focuses its filters. */
  onOpenFilters: () => void;
}

const ICON_BTN =
  'grid size-9 place-items-center rounded-xl border-0 bg-transparent text-ink-muted transition-colors hover:bg-surface-low';

export function TopbarActions({ onSearch, onOpenFilters }: TopbarActionsProps) {
  const t = useT();
  const [term, setTerm] = useState('');
  const review = useReviewCount();

  const pending = review.data ?? 0;
  const bellLabel = pending === 0 ? t('topbar.noPending') : t('topbar.pending', { count: pending });

  return (
    <div className="flex items-center gap-1">
      <form
        className="hidden w-64 items-center gap-2 rounded-xl border border-line-soft bg-surface px-3 py-1.5 text-ink-soft transition-colors focus-within:border-accent lg:flex"
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          onSearch(term.trim());
        }}
      >
        <Icon name="search" size={18} />
        <label className="sr-only" htmlFor="topbar-search">
          {t('topbar.searchLabel')}
        </label>
        <input
          id="topbar-search"
          type="search"
          className="w-full border-0 bg-transparent text-sm text-ink outline-none"
          value={term}
          placeholder={t('topbar.searchPlaceholder')}
          onChange={(event) => setTerm(event.target.value)}
        />
      </form>

      <button
        type="button"
        className={ICON_BTN}
        title={t('topbar.filters')}
        aria-label={t('topbar.filters')}
        onClick={onOpenFilters}
      >
        <Icon name="tune" size={18} />
      </button>

      <a
        className={`${ICON_BTN} relative no-underline`}
        href="#review"
        title={bellLabel}
        aria-label={bellLabel}
      >
        <Icon name="notifications" size={18} />
        {pending > 0 && (
          <span className="absolute top-2 right-2 size-2 rounded-full bg-amber-500" />
        )}
      </a>
    </div>
  );
}
