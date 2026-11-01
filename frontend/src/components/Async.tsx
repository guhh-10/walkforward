import type { ReactNode } from 'react';
import type { Query } from '../hooks/useApi';
import { useT } from '../lib/i18n';
import { Icon } from './Icon';

interface AsyncProps<T> {
  query: Query<T>;
  /** Height of the loading placeholder, in px. */
  minHeight?: number;
  /** Extra classes for the wrapper that holds the rendered data. */
  className?: string;
  children: (data: T) => ReactNode;
}

function ErrorState({ error, onRetry }: { error: Error; onRetry: () => void }) {
  const t = useT();
  return (
    <div
      className="flex items-center gap-3 rounded-2xl border border-negative-line bg-negative-bg p-4 text-negative shadow-sm"
      role="alert"
    >
      <Icon name="error" size={22} />
      <div className="flex flex-1 flex-col text-ink">
        <strong>{t('common.error')}</strong>
        <span>{error.message}</span>
      </div>
      <button
        type="button"
        className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-1.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-low"
        onClick={onRetry}
      >
        {t('common.retry')}
      </button>
    </div>
  );
}

/** Renders loading, error, or the data; dims the content while a refresh is in flight. */
export function Async<T>({ query, minHeight = 120, className, children }: AsyncProps<T>) {
  const t = useT();
  if (query.data === null) {
    if (query.error) return <ErrorState error={query.error} onRetry={query.reload} />;
    return (
      <div className="skeleton" style={{ minHeight }} role="status" aria-busy="true">
        <span className="sr-only">{t('common.loading')}</span>
      </div>
    );
  }
  return (
    <div
      className={`transition-opacity duration-150 ${query.loading ? 'opacity-55' : ''} ${className ?? ''}`}
    >
      {children(query.data)}
    </div>
  );
}
