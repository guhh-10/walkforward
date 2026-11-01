import { useEffect, useRef, useState } from 'react';
import type { ClassificationStatus, TransactionOut, TransactionType } from '../api/types';
import { Async } from '../components/Async';
import { ConfidenceBadge } from '../components/ConfidenceBadge';
import { Icon } from '../components/Icon';
import { Select } from '../components/Select';
import { StatusPill } from '../components/StatusPill';
import { TransactionDrawer } from '../components/TransactionDrawer';
import { useCategories } from '../hooks/useCategories';
import { useReviewCount, useTransactionList } from '../hooks/useTransactions';
import { useI18n } from '../lib/i18n';

const PAGE_SIZE = 10;

type Tab = 'all' | 'review' | 'income';

const TABS: { value: Tab; labelKey: string }[] = [
  { value: 'all', labelKey: 'transactions.tabs.all' },
  { value: 'review', labelKey: 'transactions.tabs.review' },
  { value: 'income', labelKey: 'transactions.tabs.income' },
];

/** Each quick tab maps onto the query parameters the list endpoint supports. */
function tabFilters(tab: Tab): { status?: ClassificationStatus; type?: TransactionType } {
  if (tab === 'review') return { status: 'PREDICTED' };
  if (tab === 'income') return { type: 'income' };
  return {};
}

function capitalize(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/**
 * Column proportions shared by the header and every row: merchant 35%,
 * category 18%, smart status 27%, amount 20%. The `minmax(0, …)` tracks let
 * each column shrink instead of pushing the table wider than its card.
 */
const ROW_COLS = 'grid-cols-[minmax(0,35fr)_minmax(0,18fr)_minmax(0,27fr)_minmax(0,20fr)]';

function TransactionRow({
  txn,
  active,
  onOpen,
}: {
  txn: TransactionOut;
  active: boolean;
  onOpen: () => void;
}) {
  const { t, format } = useI18n();
  const isIncome = txn.type === 'income';
  return (
    <li>
      <button
        type="button"
        className={`txn-row ${ROW_COLS} w-full cursor-pointer px-4 text-left transition-colors hover:bg-surface-low ${
          active ? 'bg-surface-low shadow-[inset_3px_0_0_var(--color-accent)]' : ''
        }`}
        aria-label={t('transactions.rowAria', { description: txn.description })}
        onClick={onOpen}
      >
        <span className="flex min-w-0 items-center gap-3">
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
            <span className="truncate text-md font-semibold text-primary">
              {capitalize(txn.description)}
            </span>
            <span className="text-sm text-ink-soft">{format.date(txn.date)}</span>
          </span>
        </span>

        <span className="min-w-0">
          <span className="pill max-w-full truncate">{txn.category_name}</span>
        </span>

        <span className="flex min-w-0 flex-wrap items-center gap-2">
          {txn.classification ? (
            <>
              <StatusPill status={txn.classification.status} />
              {txn.classification.status === 'PREDICTED' && (
                <ConfidenceBadge confidence={txn.classification.confidence} />
              )}
            </>
          ) : (
            <span className="pill">{t('transactions.unclassified')}</span>
          )}
        </span>

        <span
          className={`pr-1 text-right text-md font-semibold tabular-nums ${
            isIncome ? 'text-emerald-600' : 'text-primary'
          }`}
        >
          {format.signed(isIncome ? txn.amount : -txn.amount)}
        </span>
      </button>
    </li>
  );
}

export default function Transactions({
  initialSearch = '',
  autoFocusFilters = false,
}: {
  /** Search text handed over by the top bar. */
  initialSearch?: string;
  /** Moves focus to the filters on mount (top-bar filter shortcut). */
  autoFocusFilters?: boolean;
}) {
  const { t } = useI18n();
  const [tab, setTab] = useState<Tab>('all');
  const [search, setSearch] = useState(initialSearch);
  const [categoryId, setCategoryId] = useState<number | undefined>(undefined);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<TransactionOut | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (autoFocusFilters) searchRef.current?.focus();
  }, [autoFocusFilters]);

  const { status, type } = tabFilters(tab);
  const query = useTransactionList({
    q: search.trim() || undefined,
    type,
    status,
    categoryId,
    page,
    pageSize: PAGE_SIZE,
  });
  const reviewCount = useReviewCount();
  const categories = useCategories();

  const total = query.data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const filtered = search.trim() !== '' || categoryId !== undefined || tab !== 'all';
  const first = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const last = total === 0 ? 0 : first + (query.data?.items.length ?? 0) - 1;

  const filteredCategories = categories.data?.filter((c) => !type || c.type === type) ?? [];
  const allCategories = t('transactions.allCategories');

  function resetFilters() {
    setSearch('');
    setCategoryId(undefined);
    setTab('all');
    setPage(1);
  }

  function saved() {
    setSelected(null);
    query.reload();
    reviewCount.reload();
  }

  return (
    <div className="flex flex-col gap-4">
      <section className="flex flex-col gap-1.5">
        <div className="flex items-center gap-3">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('transactions.title')}
          </h1>
          <span className="pill mt-1">{t('transactions.count', { count: total })}</span>
        </div>
        <p className="text-ink-muted">{t('transactions.subtitle')}</p>
      </section>

      <nav className="flex gap-1" aria-label={t('transactions.tabs.aria')}>
        {TABS.map((option) => (
          <button
            key={option.value}
            type="button"
            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-sm font-semibold transition-colors ${
              tab === option.value
                ? 'bg-surface text-primary shadow-sm'
                : 'text-ink-soft hover:bg-surface/70 hover:text-ink'
            }`}
            aria-pressed={tab === option.value}
            aria-selected={tab === option.value}
            onClick={() => {
              setTab(option.value);
              setPage(1);
            }}
          >
            {t(option.labelKey)}
            {option.value === 'review' && (reviewCount.data ?? 0) > 0 && (
              <span className="inline-flex h-4 items-center rounded-full bg-amber-500 px-1.5 text-2xs font-semibold text-white">
                {reviewCount.data}
              </span>
            )}
          </button>
        ))}
      </nav>

      <section className="card flex flex-wrap items-center gap-3">
        <label className="flex h-9 min-w-56 flex-1 items-center gap-2 rounded-xl border border-line-soft bg-surface-low px-3 py-1 text-ink-soft transition-colors focus-within:border-accent">
          <Icon name="search" size={18} />
          <span className="sr-only">{t('transactions.searchLabel')}</span>
          <input
            ref={searchRef}
            type="search"
            className="w-full border-0 bg-transparent text-sm text-ink outline-none"
            value={search}
            placeholder={t('transactions.searchPlaceholder')}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
          />
        </label>

        <div className="w-56 max-[720px]:w-full">
          <Select
            placeholder={allCategories}
            value={categoryId ?? ''}
            options={[
              { value: '', label: allCategories },
              ...filteredCategories.map((c) => ({
                value: c.id,
                label: c.name,
              })),
            ]}
            onChange={(val) => {
              setCategoryId(val === '' ? undefined : Number(val));
              setPage(1);
            }}
          />
        </div>

        {filtered && (
          <button
            type="button"
            className="icon-btn"
            title={t('transactions.clearFilters')}
            aria-label={t('transactions.clearFilters')}
            onClick={resetFilters}
          >
            <Icon name="filter_alt_off" size={18} />
          </button>
        )}
      </section>

      <Async query={query} minHeight={320}>
        {(data) =>
          data.items.length === 0 ? (
            <section className="card flex flex-col items-start gap-2">
              <Icon name="receipt_long" size={32} className="text-ink-soft" />
              <h2 className="card__title">{t('transactions.empty.title')}</h2>
              <p className="text-ink-muted">
                {filtered ? t('transactions.empty.filtered') : t('transactions.empty.none')}
              </p>
            </section>
          ) : (
            <section className="card overflow-hidden p-0">
              <div className="scroll-slim overflow-x-auto">
                <div className="min-w-[44rem]">
                  <div
                    className={`grid ${ROW_COLS} items-center gap-x-4 border-b border-line-soft px-4 py-2.5 text-2xs font-semibold tracking-wide text-ink-soft uppercase`}
                  >
                    <span>{t('transactions.column.merchant')}</span>
                    <span>{t('transactions.column.category')}</span>
                    <span>{t('transactions.column.status')}</span>
                    <span className="pr-1 text-right">{t('transactions.column.amount')}</span>
                  </div>

                  <ul className="flex flex-col">
                    {data.items.map((txn) => (
                      <TransactionRow
                        key={txn.id}
                        txn={txn}
                        active={selected?.id === txn.id}
                        onOpen={() => setSelected(txn)}
                      />
                    ))}
                  </ul>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-4 py-3">
                <span className="card__sub">
                  {t('transactions.showing', { first, last, count: total })}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    className="btn h-9"
                    disabled={page <= 1}
                    onClick={() => setPage((current) => current - 1)}
                  >
                    {t('common.previous')}
                  </button>
                  <button
                    type="button"
                    className="btn h-9"
                    disabled={page >= pageCount}
                    onClick={() => setPage((current) => current + 1)}
                  >
                    {t('common.next')}
                  </button>
                </div>
              </div>
            </section>
          )
        }
      </Async>

      {selected && (
        <TransactionDrawer
          key={selected.id}
          txn={selected}
          onClose={() => setSelected(null)}
          onSaved={saved}
        />
      )}
    </div>
  );
}
