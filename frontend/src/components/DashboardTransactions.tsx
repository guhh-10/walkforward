import { useMemo, useState } from 'react';
import { patchTransactionCategory } from '../api/transactions';
import type { TransactionOut, TransactionType } from '../api/types';
import { useCategories } from '../hooks/useCategories';
import { useReviewCount, useTransactionList } from '../hooks/useTransactions';
import { useI18n } from '../lib/i18n';
import { Async } from './Async';
import { ConfidenceBadge } from './ConfidenceBadge';
import { Icon } from './Icon';
import { Select } from './Select';

type PreviewTab = 'all' | 'in' | 'out' | 'needsCategory';

const TABS: { value: PreviewTab; labelKey: string }[] = [
  { value: 'all', labelKey: 'dashboard.preview.tabs.all' },
  { value: 'in', labelKey: 'dashboard.preview.tabs.in' },
  { value: 'out', labelKey: 'dashboard.preview.tabs.out' },
  { value: 'needsCategory', labelKey: 'dashboard.preview.tabs.needsCategory' },
];

const PREVIEW_SIZE = 6;

/** Column proportions shared by the preview header and every row. */
const ROW_COLS = 'grid-cols-[minmax(0,28fr)_minmax(0,16fr)_minmax(0,20fr)_minmax(0,14fr)]';

const TAB_TYPE: Record<PreviewTab, TransactionType | undefined> = {
  all: undefined,
  in: 'income',
  out: 'expense',
  needsCategory: undefined,
};

function PreviewRow({
  txn,
  categoryOptions,
  onCategorize,
}: {
  txn: TransactionOut;
  categoryOptions: { value: number; label: string }[];
  onCategorize: (categoryId: number) => void;
}) {
  const { t, format } = useI18n();
  const isIncome = txn.type === 'income';

  return (
    <li className={`txn-row ${ROW_COLS} px-4 transition-colors hover:bg-surface-low`}>
      <div className="flex min-w-0 items-center gap-3">
        <span
          className={`grid size-9 shrink-0 place-items-center rounded-xl border ${
            isIncome
              ? 'border-positive-line bg-positive-bg text-positive'
              : 'border-neutral-line bg-neutral-bg text-neutral'
          }`}
        >
          <Icon name={isIncome ? 'south_west' : 'north_east'} size={18} />
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="truncate text-md font-semibold text-primary">{txn.description}</span>
          <span className="flex items-center gap-2 text-sm text-ink-soft">
            {format.date(txn.date)}
            {txn.classification?.status === 'PREDICTED' && (
              <ConfidenceBadge confidence={txn.classification.confidence} />
            )}
          </span>
        </span>
      </div>

      <div className="min-w-0 truncate text-sm text-ink-muted">
        {txn.account_name ?? t('transactions.noAccount')}
      </div>

      <div className="min-w-0">
        <Select
          value={txn.category_id}
          searchable={false}
          options={categoryOptions}
          onChange={(value) => onCategorize(Number(value))}
        />
      </div>

      <div
        className={`num pr-1 text-right text-md font-semibold ${
          isIncome ? 'text-positive' : 'text-primary'
        }`}
      >
        {format.signed(isIncome ? txn.amount : -txn.amount)}
      </div>
    </li>
  );
}

export function DashboardTransactions({ from, to }: { from?: string; to?: string }) {
  const { t } = useI18n();
  const [tab, setTab] = useState<PreviewTab>('all');
  const [error, setError] = useState<string | null>(null);

  const query = useTransactionList({
    type: TAB_TYPE[tab],
    needsCategory: tab === 'needsCategory',
    from,
    to,
    page: 1,
    pageSize: PREVIEW_SIZE,
  });
  const reviewCount = useReviewCount();
  const categories = useCategories();

  const categoryOptions = useMemo(
    () => (categories.data ?? []).map((category) => ({ value: category.id, label: category.name })),
    [categories.data],
  );

  async function categorize(id: number, categoryId: number) {
    try {
      await patchTransactionCategory(id, categoryId);
      setError(null);
      query.reload();
      reviewCount.reload();
    } catch {
      setError(t('dashboard.preview.error'));
    }
  }

  return (
    <section className="card overflow-hidden p-0">
      <div className="flex flex-wrap items-center gap-3 border-b border-line-soft p-3">
        <div className="mr-auto">
          <h2 className="card__title">{t('dashboard.preview.title')}</h2>
          <p className="card__sub">{t('dashboard.preview.subtitle')}</p>
        </div>

        <div className="segmented" role="group" aria-label={t('dashboard.preview.tabs.aria')}>
          {TABS.map((option) => (
            <button
              key={option.value}
              type="button"
              className={`segmented__item ${tab === option.value ? 'segmented__item--active' : ''}`}
              aria-pressed={tab === option.value}
              onClick={() => setTab(option.value)}
            >
              {t(option.labelKey)}
              {option.value === 'needsCategory' && (reviewCount.data ?? 0) > 0 && (
                <span className="ml-1.5 inline-flex h-4 items-center rounded-full bg-amber-500 px-1.5 text-2xs font-semibold text-white">
                  {reviewCount.data}
                </span>
              )}
            </button>
          ))}
        </div>

        <a className="btn h-9 no-underline" href="#transactions">
          {t('dashboard.preview.viewAll')}
        </a>
      </div>

      {error && (
        <p className="px-4 py-2 text-sm text-negative" role="alert">
          {error}
        </p>
      )}

      <div className="scroll-slim overflow-x-auto">
        <div className="min-w-[44rem]">
          <div
            className={`grid ${ROW_COLS} items-center gap-x-4 border-b border-line-soft px-4 py-2.5 text-2xs font-semibold tracking-wide text-ink-soft uppercase`}
          >
            <span>{t('transactions.column.merchant')}</span>
            <span>{t('transactions.column.account')}</span>
            <span>{t('transactions.column.category')}</span>
            <span className="text-right">{t('transactions.column.amount')}</span>
          </div>

          <Async query={query} minHeight={240}>
            {(page) =>
              page.items.length === 0 ? (
                <p className="empty-note">{t('dashboard.preview.empty')}</p>
              ) : (
                <ul className="flex flex-col">
                  {page.items.map((txn) => (
                    <PreviewRow
                      key={txn.id}
                      txn={txn}
                      categoryOptions={categoryOptions}
                      onCategorize={(categoryId) => void categorize(txn.id, categoryId)}
                    />
                  ))}
                </ul>
              )
            }
          </Async>
        </div>
      </div>
    </section>
  );
}
