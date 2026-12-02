import { useEffect, useMemo, useRef, useState } from 'react';
import {
  bulkTransactions,
  exportTransactions,
  patchTransactionCategory,
} from '../api/transactions';
import type { SettlementStatus, SortBy, SortDir, StatusFilter, TransactionOut } from '../api/types';
import { Async } from '../components/Async';
import { ConfidenceBadge } from '../components/ConfidenceBadge';
import { Icon } from '../components/Icon';
import { Select } from '../components/Select';
import { StatusPill } from '../components/StatusPill';
import { NetChangeCard, WeeklyFlowCard } from '../components/TransactionInsights';
import { TransactionDrawer } from '../components/TransactionDrawer';
import { useAccounts } from '../hooks/useAccounts';
import { useCashflow } from '../hooks/useCashflow';
import { useCategories } from '../hooks/useCategories';
import { useReviewCount, useTransactionList } from '../hooks/useTransactions';
import { currentMonth } from '../lib/format';
import { useI18n } from '../lib/i18n';

const PAGE_SIZES = [10, 15, 25, 50];

type Tab = 'all' | 'review' | 'income';

const TABS: { value: Tab; labelKey: string }[] = [
  { value: 'all', labelKey: 'transactions.tabs.all' },
  { value: 'review', labelKey: 'transactions.tabs.review' },
  { value: 'income', labelKey: 'transactions.tabs.income' },
];

type RangePreset = 'thisMonth' | 'last30' | 'last90' | 'ytd' | 'all' | 'custom';

const RANGE_PRESETS: { value: Exclude<RangePreset, 'custom'>; labelKey: string }[] = [
  { value: 'thisMonth', labelKey: 'transactions.range.thisMonth' },
  { value: 'last30', labelKey: 'transactions.range.last30' },
  { value: 'last90', labelKey: 'transactions.range.last90' },
  { value: 'ytd', labelKey: 'transactions.range.ytd' },
  { value: 'all', labelKey: 'transactions.range.all' },
];

const STATUS_OPTIONS: { value: StatusFilter; labelKey: string }[] = [
  { value: 'CLEARED', labelKey: 'status.CLEARED' },
  { value: 'PENDING', labelKey: 'status.PENDING' },
  { value: 'PREDICTED', labelKey: 'status.PREDICTED' },
  { value: 'CONFIRMED', labelKey: 'status.CONFIRMED' },
  { value: 'MANUALLY_CORRECTED', labelKey: 'status.MANUALLY_CORRECTED' },
];

const SETTLEMENT_TONE: Record<SettlementStatus, string> = {
  CLEARED: 'pill--positive',
  PENDING: 'pill--warning',
};

/** Column proportions shared by the header and every row. */
const ROW_COLS =
  'grid-cols-[1.5rem_minmax(0,26fr)_minmax(0,13fr)_minmax(0,18fr)_minmax(0,21fr)_minmax(0,15fr)]';

function capitalize(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function toIso(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${date.getFullYear()}-${month}-${day}`;
}

function daysAgo(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return toIso(date);
}

/** Resolves a named preset (or the custom bounds) to an inclusive date range. */
function resolveRange(
  preset: RangePreset,
  custom: { from?: string; to?: string },
): { from?: string; to?: string } {
  switch (preset) {
    case 'thisMonth':
      return { from: `${currentMonth()}-01` };
    case 'last30':
      return { from: daysAgo(29) };
    case 'last90':
      return { from: daysAgo(89) };
    case 'ytd':
      return { from: `${new Date().getFullYear()}-01-01` };
    case 'custom':
      return custom;
    default:
      return {};
  }
}

function SortHeader({
  label,
  active,
  dir,
  align = 'left',
  onClick,
}: {
  label: string;
  active: boolean;
  dir: SortDir;
  align?: 'left' | 'right';
  onClick: () => void;
}) {
  const { t } = useI18n();
  return (
    <button
      type="button"
      className={`flex cursor-pointer items-center gap-1 uppercase ${
        align === 'right' ? 'justify-end' : ''
      }`}
      aria-label={t('transactions.sortAria', { column: label })}
      onClick={onClick}
    >
      {label}
      <Icon
        name={active ? (dir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more'}
        size={14}
        className={active ? 'text-accent' : 'text-ink-soft'}
      />
    </button>
  );
}

interface RowProps {
  txn: TransactionOut;
  categoryOptions: { value: number; label: string }[];
  checked: boolean;
  onToggle: () => void;
  onOpen: () => void;
  onCategorize: (categoryId: number) => void;
}

function TransactionRow({
  txn,
  categoryOptions,
  checked,
  onToggle,
  onOpen,
  onCategorize,
}: RowProps) {
  const { t, format } = useI18n();
  const isIncome = txn.type === 'income';
  return (
    <li
      className={`txn-row ${ROW_COLS} px-4 transition-colors hover:bg-surface-low ${
        checked ? 'bg-surface-low' : ''
      }`}
    >
      <input
        type="checkbox"
        className="size-4 cursor-pointer accent-[var(--color-accent)]"
        checked={checked}
        aria-label={t('transactions.selectRow', { description: txn.description })}
        onChange={onToggle}
      />

      <button
        type="button"
        className="flex min-w-0 cursor-pointer items-center gap-3 text-left"
        aria-label={t('transactions.rowAria', { description: txn.description })}
        onClick={onOpen}
      >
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
      </button>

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

      <div className="flex min-w-0 flex-wrap items-center gap-1.5">
        <span className={`pill ${SETTLEMENT_TONE[txn.settlement_status]}`}>
          {t(`status.${txn.settlement_status}`)}
        </span>
        {txn.classification && <StatusPill status={txn.classification.status} />}
        {txn.classification?.status === 'PREDICTED' && (
          <ConfidenceBadge confidence={txn.classification.confidence} />
        )}
      </div>

      <div
        className={`num pr-1 text-right text-md font-semibold ${
          isIncome ? 'text-emerald-600' : 'text-primary'
        }`}
      >
        {format.signed(isIncome ? txn.amount : -txn.amount)}
      </div>
    </li>
  );
}

export default function Transactions({
  initialSearch = '',
  autoFocusFilters = false,
  onAddTransaction,
}: {
  /** Search text handed over by the top bar. */
  initialSearch?: string;
  /** Moves focus to the filters on mount (top-bar filter shortcut). */
  autoFocusFilters?: boolean;
  /** Opens the shared New Transaction drawer. */
  onAddTransaction: () => void;
}) {
  const { t, format } = useI18n();
  const [tab, setTab] = useState<Tab>('all');
  const [search, setSearch] = useState(initialSearch);
  const [categoryId, setCategoryId] = useState<number | undefined>(undefined);
  const [accountIds, setAccountIds] = useState<number[]>([]);
  const [statusFilter, setStatusFilter] = useState<StatusFilter | undefined>(undefined);
  const [preset, setPreset] = useState<RangePreset>('thisMonth');
  const [custom, setCustom] = useState<{ from?: string; to?: string }>({});
  const [draft, setDraft] = useState<{ from: string; to: string }>({ from: '', to: '' });
  const [sortBy, setSortBy] = useState<SortBy>('date');
  const [sortDir, setSortDir] = useState<SortDir>('desc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(PAGE_SIZES[0]);
  const [checked, setChecked] = useState<Set<number>>(new Set());
  const [bulkCategoryId, setBulkCategoryId] = useState<number | null>(null);
  const [bulkError, setBulkError] = useState<string | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [rangeOpen, setRangeOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [selected, setSelected] = useState<TransactionOut | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const filtersRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (autoFocusFilters) searchRef.current?.focus();
  }, [autoFocusFilters]);

  useEffect(() => {
    function onClickOutside(event: MouseEvent) {
      if (filtersRef.current && !filtersRef.current.contains(event.target as Node)) {
        setFiltersOpen(false);
      }
    }
    if (filtersOpen) document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, [filtersOpen]);

  const { from, to } = useMemo(
    () => (preset === 'custom' ? custom : resolveRange(preset, custom)),
    [preset, custom],
  );

  const typeFilter = tab === 'income' ? 'income' : undefined;
  const status = tab === 'review' ? 'PREDICTED' : statusFilter;

  const query = useTransactionList({
    q: search.trim() || undefined,
    type: typeFilter,
    status,
    categoryId,
    accountIds: accountIds.length > 0 ? accountIds : undefined,
    from,
    to,
    sortBy,
    sortDir,
    page,
    pageSize,
  });
  const reviewCount = useReviewCount();
  const categories = useCategories();
  const accounts = useAccounts();
  const netFlow = useCashflow('30D', 'day', from, to);
  const weeklyFlow = useCashflow('30D', 'week', from, to);

  // Selection refers to rows of the current page only; drop it when data changes.
  useEffect(() => {
    setChecked(new Set());
  }, [query.data]);

  const categoryOptions = useMemo(
    () => (categories.data ?? []).map((category) => ({ value: category.id, label: category.name })),
    [categories.data],
  );

  const total = query.data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const items = query.data?.items ?? [];
  const allOnPage = items.length > 0 && items.every((item) => checked.has(item.id));
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = total === 0 ? 0 : first + items.length - 1;

  const rangeLabel = useMemo(() => {
    if (preset !== 'custom') {
      const option = RANGE_PRESETS.find((item) => item.value === preset);
      return option ? t(option.labelKey) : t('transactions.range.customLabel');
    }
    return from && to
      ? t('transactions.range.custom', { from: format.date(from), to: format.date(to) })
      : t('transactions.range.customLabel');
  }, [preset, from, to, t, format]);

  const chips = useMemo(() => {
    const list: { key: string; label: string; clear: () => void }[] = [];
    if (preset !== 'thisMonth') {
      list.push({
        key: 'range',
        label: t('transactions.chip.range', { range: rangeLabel }),
        clear: () => {
          setPreset('thisMonth');
          setPage(1);
        },
      });
    }
    if (search.trim() !== '') {
      list.push({
        key: 'search',
        label: t('transactions.chip.search', { term: search.trim() }),
        clear: () => {
          setSearch('');
          setPage(1);
        },
      });
    }
    for (const id of accountIds) {
      const account = accounts.data?.find((item) => item.id === id);
      if (!account) continue;
      list.push({
        key: `account-${id}`,
        label: t('transactions.chip.account', { name: account.name }),
        clear: () => {
          setAccountIds((ids) => ids.filter((value) => value !== id));
          setPage(1);
        },
      });
    }
    if (categoryId !== undefined) {
      const category = categories.data?.find((item) => item.id === categoryId);
      if (category) {
        list.push({
          key: 'category',
          label: t('transactions.chip.category', { name: category.name }),
          clear: () => {
            setCategoryId(undefined);
            setPage(1);
          },
        });
      }
    }
    if (statusFilter !== undefined) {
      const option = STATUS_OPTIONS.find((item) => item.value === statusFilter);
      if (option) {
        list.push({
          key: 'status',
          label: t('transactions.chip.status', { label: t(option.labelKey) }),
          clear: () => {
            setStatusFilter(undefined);
            setPage(1);
          },
        });
      }
    }
    return list;
  }, [
    preset,
    rangeLabel,
    search,
    accountIds,
    categoryId,
    statusFilter,
    accounts.data,
    categories.data,
    t,
  ]);

  function resetFilters() {
    setSearch('');
    setCategoryId(undefined);
    setAccountIds([]);
    setStatusFilter(undefined);
    setPreset('thisMonth');
    setTab('all');
    setPage(1);
  }

  function toggleSort(by: SortBy) {
    if (sortBy === by) setSortDir((dir) => (dir === 'asc' ? 'desc' : 'asc'));
    else {
      setSortBy(by);
      setSortDir('desc');
    }
    setPage(1);
  }

  function toggleAccount(id: number) {
    setAccountIds((ids) => (ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id]));
    setPage(1);
  }

  function toggleRow(id: number) {
    setChecked((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleAll() {
    setChecked((current) => {
      const next = new Set(current);
      if (allOnPage) for (const item of items) next.delete(item.id);
      else for (const item of items) next.add(item.id);
      return next;
    });
  }

  function openRange() {
    setDraft({ from: from ?? '', to: to ?? '' });
    setRangeOpen(true);
  }

  function applyCustom() {
    setPreset('custom');
    setCustom({ from: draft.from || undefined, to: draft.to || undefined });
    setRangeOpen(false);
    setPage(1);
  }

  function reloadAll() {
    query.reload();
    reviewCount.reload();
  }

  function saved() {
    setSelected(null);
    reloadAll();
  }

  async function categorize(id: number, nextCategoryId: number) {
    try {
      await patchTransactionCategory(id, nextCategoryId);
      reloadAll();
    } catch {
      setBulkError(t('transactions.bulk.error'));
    }
  }

  async function runBulk(action: 'categorize' | 'confirm' | 'delete') {
    if (checked.size === 0) return;
    if (action === 'categorize' && bulkCategoryId === null) return;
    setBulkBusy(true);
    setBulkError(null);
    try {
      await bulkTransactions({
        action,
        ids: [...checked],
        category_id: action === 'categorize' ? bulkCategoryId : undefined,
      });
      reloadAll();
    } catch {
      setBulkError(t('transactions.bulk.error'));
    } finally {
      setBulkBusy(false);
    }
  }

  async function download() {
    setExporting(true);
    setExportError(null);
    try {
      const csv = await exportTransactions({
        q: search.trim() || undefined,
        type: typeFilter,
        status,
        category_id: categoryId,
        account_ids: accountIds.length > 0 ? accountIds : undefined,
        from,
        to,
      });
      const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'transactions.csv';
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setExportError(t('transactions.exportError'));
    } finally {
      setExporting(false);
    }
  }

  const activeFilterCount =
    accountIds.length + (categoryId !== undefined ? 1 : 0) + (statusFilter !== undefined ? 1 : 0);

  return (
    <div className="flex flex-col gap-4">
      <section className="hero-banner flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3">
            <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
              {t('transactions.title')}
            </h1>
            <span className="pill mt-1">{t('transactions.count', { count: total })}</span>
          </div>
          <p className="text-ink-muted">{t('transactions.subtitle')}</p>
          {exportError && (
            <p className="text-sm text-negative" role="alert">
              {exportError}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="btn h-9" onClick={openRange}>
            <Icon name="calendar_month" size={18} />
            {rangeLabel}
          </button>
          <button
            type="button"
            className="btn h-9"
            disabled={exporting}
            onClick={() => void download()}
          >
            <Icon name="download" size={18} />
            {t('transactions.export')}
          </button>
          <button type="button" className="btn btn--primary h-9" onClick={onAddTransaction}>
            <Icon name="add" size={18} />
            {t('transactions.new')}
          </button>
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Async query={netFlow} minHeight={196}>
          {(series) => <NetChangeCard series={series} />}
        </Async>
        <Async query={weeklyFlow} minHeight={196}>
          {(series) => <WeeklyFlowCard series={series} />}
        </Async>
      </div>

      <section className="card overflow-hidden p-0">
        <div className="flex flex-wrap items-center gap-3 border-b border-line-soft p-3">
          <div className="segmented" role="group" aria-label={t('transactions.tabs.aria')}>
            {TABS.map((option) => (
              <button
                key={option.value}
                type="button"
                className={`segmented__item ${
                  tab === option.value ? 'segmented__item--active' : ''
                }`}
                aria-pressed={tab === option.value}
                onClick={() => {
                  setTab(option.value);
                  setPage(1);
                }}
              >
                {t(option.labelKey)}
                {option.value === 'review' && (reviewCount.data ?? 0) > 0 && (
                  <span className="ml-1.5 inline-flex h-4 items-center rounded-full bg-amber-500 px-1.5 text-2xs font-semibold text-white">
                    {reviewCount.data}
                  </span>
                )}
              </button>
            ))}
          </div>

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

          <div className="relative" ref={filtersRef}>
            <button
              type="button"
              className={`btn h-9 ${activeFilterCount > 0 ? 'border-accent text-accent-strong' : ''}`}
              aria-expanded={filtersOpen}
              onClick={() => setFiltersOpen((open) => !open)}
            >
              <Icon name="tune" size={18} />
              {t('transactions.filters.button')}
              {activeFilterCount > 0 && (
                <span className="pill pill--neutral">{activeFilterCount}</span>
              )}
            </button>

            {filtersOpen && (
              <div className="absolute right-0 z-40 mt-2 w-72 rounded-xl border border-line bg-surface p-3 shadow-lg">
                <div className="flex flex-col gap-1.5">
                  <span className="metric__label">{t('transactions.filters.accounts')}</span>
                  {(accounts.data ?? []).length === 0 ? (
                    <span className="text-sm text-ink-soft">
                      {t('transactions.filters.noAccounts')}
                    </span>
                  ) : (
                    (accounts.data ?? []).map((account) => (
                      <label
                        key={account.id}
                        className="flex cursor-pointer items-center gap-2 text-sm text-ink"
                      >
                        <input
                          type="checkbox"
                          className="size-4 cursor-pointer accent-[var(--color-accent)]"
                          checked={accountIds.includes(account.id)}
                          onChange={() => toggleAccount(account.id)}
                        />
                        <span className="min-w-0 truncate">{account.name}</span>
                        {account.mask_last4 && (
                          <span className="text-2xs text-ink-soft">{`••${account.mask_last4}`}</span>
                        )}
                      </label>
                    ))
                  )}
                </div>

                <div className="mt-3 flex flex-col gap-2">
                  <Select
                    label={t('transactions.filters.category')}
                    value={categoryId ?? ''}
                    options={[
                      { value: '', label: t('transactions.allCategories') },
                      ...categoryOptions,
                    ]}
                    onChange={(value) => {
                      setCategoryId(value === '' ? undefined : Number(value));
                      setPage(1);
                    }}
                  />
                  <Select
                    label={t('transactions.filters.status')}
                    value={statusFilter ?? ''}
                    searchable={false}
                    options={[
                      { value: '', label: t('transactions.filters.anyStatus') },
                      ...STATUS_OPTIONS.map((option) => ({
                        value: option.value,
                        label: t(option.labelKey),
                      })),
                    ]}
                    onChange={(value) => {
                      setStatusFilter(value === '' ? undefined : (value as StatusFilter));
                      setPage(1);
                    }}
                  />
                </div>

                <div className="mt-3 flex items-center justify-between gap-2 border-t border-line-soft pt-3">
                  <button type="button" className="btn btn--ghost h-8" onClick={resetFilters}>
                    {t('transactions.filters.clearAll')}
                  </button>
                  <button
                    type="button"
                    className="btn btn--primary h-8"
                    onClick={() => setFiltersOpen(false)}
                  >
                    {t('transactions.filters.done')}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {chips.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 border-b border-line-soft px-3 py-2">
            {chips.map((chip) => (
              <span key={chip.key} className="chip">
                {chip.label}
                <button
                  type="button"
                  className="cursor-pointer text-ink-soft transition-colors hover:text-ink"
                  aria-label={t('transactions.chip.remove', { label: chip.label })}
                  onClick={chip.clear}
                >
                  <Icon name="close" size={14} />
                </button>
              </span>
            ))}
            <button
              type="button"
              className="ml-auto cursor-pointer text-2xs font-semibold text-accent-strong hover:underline"
              onClick={resetFilters}
            >
              {t('transactions.clearFilters')}
            </button>
          </div>
        )}

        {checked.size > 0 && (
          <div className="flex flex-wrap items-center gap-3 border-b border-line-soft bg-surface-low px-3 py-2.5">
            <span className="text-sm font-semibold text-ink">
              {t('transactions.bulk.selected', { count: checked.size })}
            </span>
            <div className="w-48">
              <Select
                value={bulkCategoryId ?? ''}
                placeholder={t('transactions.bulk.pickCategory')}
                options={categoryOptions}
                onChange={(value) => setBulkCategoryId(value === '' ? null : Number(value))}
              />
            </div>
            <button
              type="button"
              className="btn btn--primary h-9"
              disabled={bulkBusy || bulkCategoryId === null}
              onClick={() => void runBulk('categorize')}
            >
              <Icon name="category" size={18} />
              {t('transactions.bulk.categorize')}
            </button>
            <button
              type="button"
              className="btn h-9"
              disabled={bulkBusy}
              onClick={() => void runBulk('confirm')}
            >
              <Icon name="done_all" size={18} />
              {t('transactions.bulk.confirm')}
            </button>
            <button
              type="button"
              className="btn h-9"
              disabled={bulkBusy}
              onClick={() => void runBulk('delete')}
            >
              <Icon name="delete" size={18} />
              {t('transactions.bulk.delete')}
            </button>
            <button
              type="button"
              className="btn btn--ghost h-9"
              onClick={() => setChecked(new Set())}
            >
              {t('transactions.bulk.clear')}
            </button>
            {bulkError && <span className="text-sm text-negative">{bulkError}</span>}
          </div>
        )}

        <Async query={query} minHeight={320}>
          {(data) =>
            data.items.length === 0 ? (
              <div className="flex flex-col items-start gap-2 p-4">
                <Icon name="receipt_long" size={32} className="text-ink-soft" />
                <h2 className="card__title">{t('transactions.empty.title')}</h2>
                <p className="text-ink-muted">
                  {chips.length > 0
                    ? t('transactions.empty.filtered')
                    : t('transactions.empty.none')}
                </p>
              </div>
            ) : (
              <>
                <div className="scroll-slim overflow-x-auto">
                  <div className="min-w-[52rem]">
                    <div
                      className={`grid ${ROW_COLS} items-center gap-x-4 border-b border-line-soft px-4 py-2.5 text-2xs font-semibold tracking-wide text-ink-soft uppercase`}
                    >
                      <input
                        type="checkbox"
                        className="size-4 cursor-pointer accent-[var(--color-accent)]"
                        checked={allOnPage}
                        aria-label={t('transactions.selectAll')}
                        onChange={toggleAll}
                      />
                      <SortHeader
                        label={t('transactions.column.merchant')}
                        active={sortBy === 'date'}
                        dir={sortDir}
                        onClick={() => toggleSort('date')}
                      />
                      <span>{t('transactions.column.account')}</span>
                      <span>{t('transactions.column.category')}</span>
                      <span>{t('transactions.column.status')}</span>
                      <SortHeader
                        label={t('transactions.column.amount')}
                        active={sortBy === 'amount'}
                        dir={sortDir}
                        align="right"
                        onClick={() => toggleSort('amount')}
                      />
                    </div>

                    <ul className="flex flex-col">
                      {data.items.map((txn) => (
                        <TransactionRow
                          key={txn.id}
                          txn={txn}
                          categoryOptions={categoryOptions}
                          checked={checked.has(txn.id)}
                          onToggle={() => toggleRow(txn.id)}
                          onOpen={() => setSelected(txn)}
                          onCategorize={(nextCategoryId) => void categorize(txn.id, nextCategoryId)}
                        />
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-4 py-3">
                  <span className="card__sub">
                    {t('transactions.showing', { first, last, count: total })}
                  </span>
                  <div className="flex flex-wrap items-center gap-3">
                    <label className="flex items-center gap-2 text-sm text-ink-soft">
                      {t('transactions.rowsPerPage')}
                      <select
                        className="cursor-pointer rounded-lg border border-line bg-surface px-2 py-1 text-sm text-ink outline-none focus:border-accent"
                        value={pageSize}
                        onChange={(event) => {
                          setPageSize(Number(event.target.value));
                          setPage(1);
                        }}
                      >
                        {PAGE_SIZES.map((size) => (
                          <option key={size} value={size}>
                            {size}
                          </option>
                        ))}
                      </select>
                    </label>
                    <span className="card__sub">{t('transactions.page', { page, pageCount })}</span>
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
                </div>
              </>
            )
          }
        </Async>
      </section>

      {rangeOpen && (
        <div className="fixed inset-0 z-50">
          <button
            type="button"
            className="absolute inset-0 cursor-default bg-slate-900/40"
            aria-label={t('common.close')}
            onClick={() => setRangeOpen(false)}
          />
          <div
            className="absolute top-24 left-1/2 w-full max-w-md -translate-x-1/2 rounded-2xl border border-line bg-surface p-5 shadow-2xl"
            role="dialog"
            aria-modal="true"
            aria-label={t('transactions.range.title')}
          >
            <h2 className="text-2xl font-semibold tracking-tight text-primary">
              {t('transactions.range.title')}
            </h2>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {RANGE_PRESETS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  className={`chip ${
                    preset === option.value ? 'border-accent text-accent-strong' : ''
                  }`}
                  aria-pressed={preset === option.value}
                  onClick={() => {
                    setPreset(option.value);
                    setCustom({});
                    setRangeOpen(false);
                    setPage(1);
                  }}
                >
                  {t(option.labelKey)}
                </button>
              ))}
            </div>

            <div className="mt-4 flex flex-col gap-3">
              <label className="flex flex-col gap-1">
                <span className="metric__label">{t('transactions.range.from')}</span>
                <input
                  type="date"
                  className="rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent"
                  value={draft.from}
                  onChange={(event) =>
                    setDraft((value) => ({ ...value, from: event.target.value }))
                  }
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="metric__label">{t('transactions.range.to')}</span>
                <input
                  type="date"
                  className="rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent"
                  value={draft.to}
                  onChange={(event) => setDraft((value) => ({ ...value, to: event.target.value }))}
                />
              </label>
            </div>

            <div className="mt-4 flex items-center justify-between gap-2">
              <button
                type="button"
                className="btn btn--ghost h-9"
                onClick={() => {
                  setDraft({ from: '', to: '' });
                  setPreset('thisMonth');
                  setCustom({});
                  setRangeOpen(false);
                  setPage(1);
                }}
              >
                {t('transactions.range.clear')}
              </button>
              <button type="button" className="btn btn--primary h-9" onClick={applyCustom}>
                {t('transactions.range.apply')}
              </button>
            </div>
          </div>
        </div>
      )}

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
