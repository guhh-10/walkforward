import type { TransactionPage } from '../api/types';
import { useI18n } from '../lib/i18n';
import { ConfidenceBadge } from './ConfidenceBadge';
import { Icon } from './Icon';

export function RecentActivity({ page }: { page: TransactionPage }) {
  const { t, format } = useI18n();
  return (
    <section className="rounded-2xl border border-line bg-surface p-4 shadow-sm">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-primary">
            {t('recent.title')}
          </h2>
          <p className="text-sm text-ink-soft">{t('recent.subtitle')}</p>
        </div>
      </div>

      {page.items.length === 0 ? (
        <p className="py-4 text-center text-ink-soft">{t('recent.empty')}</p>
      ) : (
        <ul className="flex flex-col">
          {page.items.map((txn) => {
            const isIncome = txn.type === 'income';
            return (
              <li
                key={txn.id}
                className="flex items-center gap-3.5 border-t border-slate-100 px-2 py-3 first:border-t-0"
              >
                <div
                  className={`grid size-9 shrink-0 place-items-center rounded-xl border ${
                    isIncome
                      ? 'border-positive-line bg-positive-bg text-positive'
                      : 'border-neutral-line bg-neutral-bg text-neutral'
                  }`}
                >
                  <Icon name={isIncome ? 'south_west' : 'north_east'} size={18} />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-lg font-semibold text-primary">
                    {txn.description}
                  </div>
                  <div className="flex items-center gap-2 text-sm text-ink-soft">
                    {txn.category_name} • {format.date(txn.date)}
                    {txn.is_future && (
                      <span className="pill pill--neutral">{t('recent.upcoming')}</span>
                    )}
                    {txn.classification?.status === 'PREDICTED' && (
                      <ConfidenceBadge confidence={txn.classification.confidence} />
                    )}
                  </div>
                </div>
                <div
                  className={`shrink-0 text-md font-semibold tabular-nums ${
                    isIncome ? 'text-emerald-600' : 'text-primary'
                  }`}
                >
                  {format.signed(isIncome ? txn.amount : -txn.amount)}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
