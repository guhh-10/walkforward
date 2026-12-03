import { useEffect, useState } from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  createHolding,
  exportInvestmentsCsv,
  setAllocationTargets,
  syncInvestments,
  updateHolding,
} from '../api/investments';
import type {
  AllocationResponse,
  AssetClass,
  AssetType,
  Holding,
  InvestmentAction,
  Mover,
  SeriesPoint,
  Timeframe,
} from '../api/types';
import { Async } from '../components/Async';
import { Icon } from '../components/Icon';
import { Select } from '../components/Select';
import { useAccounts } from '../hooks/useAccounts';
import {
  useAllocation,
  useHoldings,
  useInvestmentActivity,
  useInvestmentsSummary,
  useMovers,
} from '../hooks/useInvestments';
import { useI18n } from '../lib/i18n';
import { COLORS } from '../lib/palette';

/** Up is emerald, down is rose — the same pairing used across the app. */
const UP = '#10b981';
const DOWN = '#ef4444';

const TIMEFRAMES: Timeframe[] = ['1D', '1W', '1M', '3M', 'YTD', '1Y', 'ALL'];

type HoldingFilter = 'all' | 'stock' | 'etf' | 'bond';

const HOLDING_FILTERS: { value: HoldingFilter; labelKey: string }[] = [
  { value: 'all', labelKey: 'investments.holdings.allLabel' },
  { value: 'stock', labelKey: 'investments.holdings.stocks' },
  { value: 'etf', labelKey: 'investments.holdings.etfs' },
  { value: 'bond', labelKey: 'investments.holdings.bonds' },
];

/** Allocation classes in the canonical order the API returns them (§4.3). */
const CLASS_ORDER: AssetClass[] = ['us_equities', 'intl_equities', 'fixed_income', 'cash'];

const CLASS_COLORS: Record<AssetClass, string> = {
  us_equities: '#0f172a',
  intl_equities: '#3b82f6',
  fixed_income: '#10b981',
  cash: '#cbd5e1',
};

const ASSET_TYPES: AssetType[] = ['stock', 'etf', 'bond', 'cash'];

const ACTIVITY_ICON: Record<InvestmentAction, string> = {
  BUY: 'shopping_cart',
  SELL: 'sell',
  DRIP: 'currency_exchange',
  DEPOSIT: 'account_balance',
  WITHDRAWAL: 'payments',
};

/** Actions that add money to the portfolio, tinted emerald in the stream. */
const INFLOW_ACTIONS: InvestmentAction[] = ['DRIP', 'DEPOSIT'];

const INPUT_CLASS =
  'w-full rounded-xl border border-line bg-surface-low px-3 py-2 text-base text-ink outline-none transition-colors focus:border-accent disabled:opacity-55';

/** A 60×18 polyline over the snapshot closes; no axes, so it reads as a trend only. */
function Sparkline({ points, tone }: { points: number[]; tone: string }) {
  if (points.length < 2) {
    return <span className="block h-4 w-15 rounded bg-surface-low" aria-hidden="true" />;
  }
  const min = Math.min(...points);
  const max = Math.max(...points);
  const span = max - min || 1;
  const width = 60;
  const height = 18;
  const step = width / (points.length - 1);
  const coords = points
    .map(
      (value, index) =>
        `${(index * step).toFixed(1)},${(height - ((value - min) / span) * height).toFixed(1)}`,
    )
    .join(' ');

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className="shrink-0"
      aria-hidden="true"
    >
      <polyline
        points={coords}
        fill="none"
        stroke={tone}
        strokeWidth={1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** Portfolio value vs. the S&P 500 (normalised to the same starting value). */
function PortfolioChart({ series }: { series: SeriesPoint[] }) {
  const { t, format } = useI18n();
  const nameOf = (key: string) =>
    key === 'portfolio'
      ? t('investments.portfolio.legendPortfolio')
      : t('investments.portfolio.legendBenchmarkShort');

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={series} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id="portfolioFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#3b82f6" stopOpacity={0.24} />
              <stop offset="55%" stopColor="#10b981" stopOpacity={0.14} />
              <stop offset="100%" stopColor="#10b981" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="portfolioStroke" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#3b82f6" />
              <stop offset="100%" stopColor="#10b981" />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={COLORS.grid} strokeDasharray="4 4" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={(value: string) => format.date(value)}
            tick={{ fontSize: 11, fill: COLORS.axis }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
            minTickGap={24}
          />
          <YAxis
            tickFormatter={(value: number) => format.compact(value)}
            tick={{ fontSize: 11, fill: COLORS.axis }}
            tickLine={false}
            axisLine={false}
            width={56}
            domain={['auto', 'auto']}
          />
          <Tooltip
            cursor={{ stroke: COLORS.axis, strokeDasharray: '3 3' }}
            contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
            labelFormatter={(value) => format.date(String(value))}
            formatter={(value, key) => [format.currency(Number(value)), nameOf(String(key))]}
          />
          <Area
            type="monotone"
            dataKey="portfolio"
            stroke="url(#portfolioStroke)"
            strokeWidth={2.5}
            fill="url(#portfolioFill)"
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="benchmark"
            stroke={COLORS.marker}
            strokeWidth={1.5}
            strokeDasharray="4 4"
            dot={false}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Donut of the current mix; the centre reads the class count. */
function AllocationDonut({ allocation }: { allocation: AllocationResponse }) {
  const { t, format } = useI18n();
  const slices = CLASS_ORDER.map((assetClass) => {
    const slice = allocation.slices.find((item) => item.asset_class === assetClass);
    return {
      key: assetClass,
      value: slice?.value ?? 0,
      pct: slice?.pct ?? 0,
      fill: CLASS_COLORS[assetClass],
    };
  }).filter((slice) => slice.value > 0);

  if (slices.length === 0) {
    return (
      <div className="flex flex-col items-center gap-2 py-6 text-center">
        <div className="mx-auto size-40 rounded-full border-[18px] border-slate-100" />
        <p className="empty-note">{t('investments.allocation.empty')}</p>
      </div>
    );
  }

  return (
    <div className="relative my-4">
      <ResponsiveContainer width="100%" height={176}>
        <PieChart>
          <Pie
            data={slices}
            dataKey="value"
            nameKey="key"
            innerRadius="74%"
            outerRadius="100%"
            paddingAngle={slices.length > 1 ? 2 : 0}
            stroke="none"
          />
        </PieChart>
      </ResponsiveContainer>
      <div
        className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center"
        aria-hidden="true"
      >
        <span className="num text-2xl leading-tight font-bold text-primary">{slices.length}</span>
        <span className="text-2xs text-ink-soft">{t('investments.allocation.classes')}</span>
      </div>
      <span className="sr-only">
        {t('investments.allocation.aria', { value: format.currency(allocation.total_value) })}
      </span>
    </div>
  );
}

interface AddHoldingModalProps {
  onClose: () => void;
  onSaved: () => void;
}

function AddHoldingModal({ onClose, onSaved }: AddHoldingModalProps) {
  const { t } = useI18n();
  const accounts = useAccounts();
  const [ticker, setTicker] = useState('');
  const [name, setName] = useState('');
  const [assetType, setAssetType] = useState<AssetType>('etf');
  const [assetClass, setAssetClass] = useState<AssetClass>('us_equities');
  const [shares, setShares] = useState('');
  const [avgCost, setAvgCost] = useState('');
  const [price, setPrice] = useState('');
  const [accountId, setAccountId] = useState<number | null>(null);
  const [watchOnly, setWatchOnly] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  async function submit() {
    if (ticker.trim() === '') {
      setError(t('investments.modal.error.ticker'));
      return;
    }
    if (name.trim() === '') {
      setError(t('investments.modal.error.name'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createHolding({
        ticker: ticker.trim(),
        name: name.trim(),
        asset_type: assetType,
        asset_class: assetClass,
        shares: Number(shares) || 0,
        avg_cost: Number(avgCost) || 0,
        current_price: Number(price) || 0,
        account_id: accountId,
        is_watchlist: watchOnly,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('investments.modal.error.save'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40 backdrop-blur-sm"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <div
        className="relative flex w-full max-w-md flex-col gap-4 rounded-2xl border border-line bg-surface p-6 shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="holding-modal-title"
      >
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h2
            id="holding-modal-title"
            className="text-2xl font-semibold tracking-tight text-primary"
          >
            {t('investments.modal.title')}
          </h2>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </div>

        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-3 max-[900px]:grid-cols-1">
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('investments.modal.ticker')}</span>
              <input
                className={`${INPUT_CLASS} num uppercase`}
                type="text"
                value={ticker}
                disabled={busy}
                placeholder={t('investments.modal.tickerPlaceholder')}
                onChange={(event) => setTicker(event.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('investments.modal.name')}</span>
              <input
                className={INPUT_CLASS}
                type="text"
                value={name}
                disabled={busy}
                placeholder={t('investments.modal.namePlaceholder')}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-3 max-[900px]:grid-cols-1">
            <Select
              label={t('investments.modal.assetType')}
              value={assetType}
              disabled={busy}
              searchable={false}
              options={ASSET_TYPES.map((value) => ({
                value,
                label: t(`investments.type.${value}`),
              }))}
              onChange={(value) => setAssetType(value as AssetType)}
            />
            <Select
              label={t('investments.modal.assetClass')}
              value={assetClass}
              disabled={busy}
              searchable={false}
              options={CLASS_ORDER.map((value) => ({
                value,
                label: t(`investments.class.${value}`),
              }))}
              onChange={(value) => setAssetClass(value as AssetClass)}
            />
          </div>

          <div className="grid grid-cols-3 gap-3 max-[900px]:grid-cols-1">
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('investments.modal.shares')}</span>
              <input
                className={`${INPUT_CLASS} num`}
                type="number"
                min="0"
                step="0.0001"
                inputMode="decimal"
                value={shares}
                disabled={busy || watchOnly}
                onChange={(event) => setShares(event.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('investments.modal.avgCost')}</span>
              <input
                className={`${INPUT_CLASS} num`}
                type="number"
                min="0"
                step="0.01"
                inputMode="decimal"
                value={avgCost}
                disabled={busy || watchOnly}
                onChange={(event) => setAvgCost(event.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="metric__label">{t('investments.modal.price')}</span>
              <input
                className={`${INPUT_CLASS} num`}
                type="number"
                min="0"
                step="0.01"
                inputMode="decimal"
                value={price}
                disabled={busy}
                onChange={(event) => setPrice(event.target.value)}
              />
            </label>
          </div>

          <Select
            label={t('investments.modal.account')}
            value={accountId ?? ''}
            disabled={busy}
            options={[
              { value: '', label: t('investments.modal.accountNone') },
              ...(accounts.data ?? []).map((account) => ({
                value: account.id,
                label: account.name,
              })),
            ]}
            onChange={(value) => setAccountId(value === '' ? null : Number(value))}
          />

          <label className="flex cursor-pointer items-center gap-2 text-sm text-primary">
            <input
              type="checkbox"
              className="accent-[var(--color-accent)]"
              checked={watchOnly}
              disabled={busy}
              onChange={(event) => setWatchOnly(event.target.checked)}
            />
            {t('investments.modal.watchlist')}
          </label>

          {error && (
            <p className="text-sm text-negative" role="alert">
              {error}
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 pt-1">
          <button type="button" className="btn btn--ghost h-9" onClick={onClose} disabled={busy}>
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className="btn btn--primary h-9"
            disabled={busy}
            onClick={() => void submit()}
          >
            <Icon name="add" size={18} />
            {t('investments.modal.submit')}
          </button>
        </div>
      </div>
    </div>
  );
}

function TargetWeightsModal({
  allocation,
  onClose,
  onSaved,
}: {
  allocation: AllocationResponse;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t, format } = useI18n();
  const [draft, setDraft] = useState<Record<AssetClass, number>>(
    () =>
      Object.fromEntries(
        CLASS_ORDER.map((assetClass) => [
          assetClass,
          allocation.slices.find((slice) => slice.asset_class === assetClass)?.target_pct ?? 0,
        ]),
      ) as Record<AssetClass, number>,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  const total = CLASS_ORDER.reduce((sum, assetClass) => sum + draft[assetClass], 0);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await setAllocationTargets(
        CLASS_ORDER.map((assetClass) => ({
          asset_class: assetClass,
          target_pct: draft[assetClass],
        })),
      );
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('investments.targets.error'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40 backdrop-blur-sm"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <div
        className="relative flex w-full max-w-md flex-col gap-4 rounded-2xl border border-line bg-surface p-6 shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="targets-modal-title"
      >
        <div className="flex items-center justify-between border-b border-line pb-3">
          <div>
            <h2
              id="targets-modal-title"
              className="text-2xl font-semibold tracking-tight text-primary"
            >
              {t('investments.targets.title')}
            </h2>
            <p className="card__sub mt-0.5">{t('investments.targets.subtitle')}</p>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </div>

        <div className="flex flex-col gap-4">
          {CLASS_ORDER.map((assetClass) => (
            <div key={assetClass} className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-2 text-sm font-medium text-primary">
                  <span
                    className="size-2.5 rounded-full"
                    style={{ background: CLASS_COLORS[assetClass] }}
                  />
                  {t(`investments.class.${assetClass}`)}
                </span>
                <span className="num text-sm font-semibold text-primary">
                  {format.percent(draft[assetClass], 0)}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={draft[assetClass]}
                disabled={busy}
                aria-label={t('investments.targets.sliderAria', {
                  name: t(`investments.class.${assetClass}`),
                })}
                onChange={(event) =>
                  setDraft((current) => ({ ...current, [assetClass]: Number(event.target.value) }))
                }
                className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-line disabled:opacity-55"
                style={{ accentColor: CLASS_COLORS[assetClass] }}
              />
            </div>
          ))}

          <div className="flex items-center justify-between border-t border-line pt-3">
            <span className="text-sm text-ink-muted">{t('investments.targets.total')}</span>
            <span
              className={`num text-sm font-semibold ${total === 100 ? 'text-positive' : 'text-negative'}`}
            >
              {format.percent(total, 0)}
            </span>
          </div>

          {error && (
            <p className="text-sm text-negative" role="alert">
              {error}
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 pt-1">
          <button type="button" className="btn btn--ghost h-9" onClick={onClose} disabled={busy}>
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className="btn btn--primary h-9"
            disabled={busy}
            onClick={() => void submit()}
          >
            {t('investments.targets.save')}
          </button>
        </div>
      </div>
    </div>
  );
}

function WatchlistModal({
  holdings,
  onClose,
  onSaved,
}: {
  holdings: Holding[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [ticker, setTicker] = useState('');
  const [name, setName] = useState('');
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  async function toggle(holding: Holding) {
    setBusyId(holding.id);
    setError(null);
    try {
      await updateHolding(holding.id, { is_watchlist: !holding.is_watchlist });
      onSaved();
    } catch {
      setError(t('investments.watchlist.error'));
    } finally {
      setBusyId(null);
    }
  }

  async function add() {
    if (ticker.trim() === '' || name.trim() === '') {
      setError(t('investments.watchlist.errorRequired'));
      return;
    }
    setAdding(true);
    setError(null);
    try {
      await createHolding({
        ticker: ticker.trim(),
        name: name.trim(),
        asset_type: 'stock',
        asset_class: 'us_equities',
        is_watchlist: true,
      });
      setTicker('');
      setName('');
      onSaved();
    } catch {
      setError(t('investments.watchlist.error'));
    } finally {
      setAdding(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40 backdrop-blur-sm"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <div
        className="relative flex max-h-[85vh] w-full max-w-md flex-col gap-4 rounded-2xl border border-line bg-surface p-6 shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="watchlist-modal-title"
      >
        <div className="flex items-center justify-between border-b border-line pb-3">
          <div>
            <h2
              id="watchlist-modal-title"
              className="text-2xl font-semibold tracking-tight text-primary"
            >
              {t('investments.watchlist.title')}
            </h2>
            <p className="card__sub mt-0.5">{t('investments.watchlist.subtitle')}</p>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </div>

        <div className="scroll-slim flex-1 overflow-y-auto">
          {holdings.length === 0 ? (
            <p className="empty-note">{t('investments.watchlist.empty')}</p>
          ) : (
            <ul className="flex flex-col divide-y divide-line-soft">
              {holdings.map((holding) => (
                <li key={holding.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="flex min-w-0 items-center gap-2.5">
                    <span className="grid size-8 shrink-0 place-items-center rounded-lg border border-line bg-surface-low text-2xs font-bold text-primary">
                      {holding.ticker.slice(0, 4)}
                    </span>
                    <span className="flex min-w-0 flex-col">
                      <span className="truncate text-sm font-medium text-primary">
                        {holding.name}
                      </span>
                      <span className="text-2xs text-ink-soft">{holding.ticker}</span>
                    </span>
                  </span>
                  <button
                    type="button"
                    className={`btn h-8 ${holding.is_watchlist ? '' : 'btn--primary'}`}
                    disabled={busyId === holding.id}
                    onClick={() => void toggle(holding)}
                  >
                    {t(
                      holding.is_watchlist
                        ? 'investments.watchlist.untrack'
                        : 'investments.watchlist.track',
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="border-t border-line pt-4">
          <p className="mb-2 text-sm text-ink-soft">{t('investments.watchlist.addHint')}</p>
          <div className="flex items-end gap-2">
            <label className="flex w-24 flex-col gap-1">
              <span className="metric__label">{t('investments.watchlist.ticker')}</span>
              <input
                className={`${INPUT_CLASS} num uppercase`}
                type="text"
                value={ticker}
                disabled={adding}
                onChange={(event) => setTicker(event.target.value)}
              />
            </label>
            <label className="flex flex-1 flex-col gap-1">
              <span className="metric__label">{t('investments.watchlist.name')}</span>
              <input
                className={INPUT_CLASS}
                type="text"
                value={name}
                disabled={adding}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <button
              type="button"
              className="btn btn--primary h-9"
              disabled={adding}
              onClick={() => void add()}
            >
              <Icon name="add" size={18} />
              {t('investments.watchlist.add')}
            </button>
          </div>
          {error && (
            <p className="mt-2 text-sm text-negative" role="alert">
              {error}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export default function Investments() {
  const { t, format } = useI18n();

  const [timeframe, setTimeframe] = useState<Timeframe>('YTD');
  const [filter, setFilter] = useState<HoldingFilter>('all');
  const [moverMode, setMoverMode] = useState<'movers' | 'watchlist'>('movers');
  const [adding, setAdding] = useState(false);
  const [managingTargets, setManagingTargets] = useState(false);
  const [managingWatchlist, setManagingWatchlist] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [message, setMessage] = useState<{ tone: 'positive' | 'negative'; text: string } | null>(
    null,
  );

  const summaryQuery = useInvestmentsSummary(timeframe);
  const allocationQuery = useAllocation();
  const holdingsQuery = useHoldings('all');
  const moversQuery = useMovers(moverMode);
  const activityQuery = useInvestmentActivity(6);

  const holdings = holdingsQuery.data?.items ?? [];
  const visibleHoldings =
    filter === 'all' ? holdings : holdings.filter((holding) => holding.asset_type === filter);

  function reloadAll() {
    summaryQuery.reload();
    allocationQuery.reload();
    holdingsQuery.reload();
    moversQuery.reload();
    activityQuery.reload();
  }

  async function syncNow() {
    setSyncing(true);
    setMessage(null);
    try {
      await syncInvestments(true);
      reloadAll();
    } catch {
      setMessage({ tone: 'negative', text: t('investments.syncError') });
    } finally {
      setSyncing(false);
    }
  }

  async function downloadCsv() {
    setExporting(true);
    setMessage(null);
    try {
      const csv = await exportInvestmentsCsv();
      const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'investments.csv';
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setMessage({ tone: 'negative', text: t('investments.holdings.exportError') });
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <section className="hero-banner flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('investments.title')}
          </h1>
          <p className="text-ink-muted">{t('investments.subtitle')}</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="segmented" role="group" aria-label={t('investments.timeframeAria')}>
            {TIMEFRAMES.map((option) => (
              <button
                key={option}
                type="button"
                className={`segmented__item ${timeframe === option ? 'segmented__item--active' : ''}`}
                aria-pressed={timeframe === option}
                onClick={() => setTimeframe(option)}
              >
                {option}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn h-9"
            disabled={syncing}
            onClick={() => void syncNow()}
          >
            <Icon name="sync" size={18} />
            {t('investments.sync')}
          </button>
          <button type="button" className="btn btn--primary h-9" onClick={() => setAdding(true)}>
            <Icon name="add" size={18} />
            {t('investments.addHolding')}
          </button>
        </div>
      </section>

      {message && (
        <p
          className={`text-sm ${message.tone === 'positive' ? 'text-positive' : 'text-negative'}`}
          role="status"
        >
          {message.text}
        </p>
      )}

      <Async query={summaryQuery} minHeight={360}>
        {(summary) => (
          <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="flex flex-col justify-between rounded-2xl border border-line bg-surface p-6 shadow-sm lg:col-span-8">
              <div>
                <div className="dark-focal flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <span className="block text-2xs font-semibold tracking-wider text-white/80 uppercase">
                      {t('investments.portfolio.totalValue')}
                    </span>
                    <div className="mt-1 flex items-baseline gap-3">
                      <span className="num text-3xl font-bold text-white">
                        {format.currencyFit(summary.total_portfolio_value, 14)}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-secondary/25 px-2.5 py-0.5 text-2xs font-semibold text-white">
                        <Icon
                          name={summary.period_return >= 0 ? 'trending_up' : 'trending_down'}
                          size={14}
                        />
                        <span className="num">
                          {t('investments.portfolio.periodReturn', {
                            amount: format.signed(summary.period_return),
                            pct:
                              summary.period_return_pct === null
                                ? ''
                                : format.percent(summary.period_return_pct),
                            timeframe,
                          })}
                        </span>
                      </span>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-6">
                    <div className="text-right">
                      <span className="block text-2xs font-semibold tracking-wider text-white/75 uppercase">
                        {t('investments.portfolio.invested')}
                      </span>
                      <span className="num mt-0.5 block text-md font-semibold text-white">
                        {format.currency(summary.total_invested)}
                      </span>
                    </div>
                    <div className="text-right">
                      <span className="block text-2xs font-semibold tracking-wider text-white/75 uppercase">
                        {t('investments.portfolio.cash')}
                      </span>
                      <span className="num mt-0.5 block text-md font-semibold text-white">
                        {format.currency(summary.cash_balance)}
                      </span>
                    </div>
                    <div className="text-right">
                      <span className="block text-2xs font-semibold tracking-wider text-white/75 uppercase">
                        {t('investments.portfolio.gains')}
                      </span>
                      <span className="num mt-0.5 block text-md font-semibold text-emerald-100">
                        {format.signed(summary.unrealized_gains)}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-3 pb-2">
                  <div className="flex items-center gap-5 text-2xs font-semibold">
                    <span className="flex items-center gap-1.5">
                      <span className="inline-block h-0.5 w-3 rounded-full bg-gradient-to-r from-accent to-secondary" />
                      <span className="text-primary">
                        {t('investments.portfolio.legendPortfolio')}
                      </span>
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="inline-block h-0.5 w-3 rounded-full bg-ink-soft" />
                      <span className="text-ink-soft">
                        {summary.benchmark_return_pct === null
                          ? t('investments.portfolio.legendBenchmarkShort')
                          : t('investments.portfolio.legendBenchmark', {
                              pct: format.percent(summary.benchmark_return_pct),
                            })}
                      </span>
                    </span>
                  </div>
                  <span className="num text-2xs text-ink-soft">
                    {summary.updated_at
                      ? t('investments.updated', { time: format.dateTime(summary.updated_at) })
                      : ''}
                  </span>
                </div>
              </div>

              {summary.series.length === 0 ? (
                <div className="flex flex-1 flex-col items-center justify-center gap-2 py-10 text-center">
                  <Icon name="show_chart" size={28} className="text-ink-soft" />
                  <p className="empty-note">{t('investments.portfolio.empty')}</p>
                </div>
              ) : (
                <PortfolioChart series={summary.series} />
              )}
            </div>

            <div className="flex flex-col justify-between rounded-2xl border border-line bg-surface p-6 shadow-sm lg:col-span-4">
              <div>
                <div className="flex items-center justify-between pb-3">
                  <div>
                    <h2 className="text-md font-semibold text-primary">
                      {t('investments.allocation.title')}
                    </h2>
                    <p className="text-sm text-ink-muted">{t('investments.allocation.subtitle')}</p>
                  </div>
                  <button
                    type="button"
                    className="icon-btn"
                    aria-label={t('investments.targets.title')}
                    onClick={() => setManagingTargets(true)}
                  >
                    <Icon name="tune" size={20} />
                  </button>
                </div>

                <AllocationDonut
                  allocation={allocationQuery.data ?? { slices: [], total_value: 0 }}
                />

                <ul className="mt-2 flex flex-col gap-2.5">
                  {CLASS_ORDER.map((assetClass) => {
                    const slice = allocationQuery.data?.slices.find(
                      (item) => item.asset_class === assetClass,
                    );
                    return (
                      <li
                        key={assetClass}
                        className="flex items-center justify-between rounded-lg p-2 transition-colors hover:bg-bg"
                      >
                        <span className="flex items-center gap-2.5">
                          <span
                            className="size-2.5 shrink-0 rounded-full"
                            style={{ background: CLASS_COLORS[assetClass] }}
                          />
                          <span className="text-md text-primary">
                            {t(`investments.class.${assetClass}`)}
                          </span>
                        </span>
                        <span className="num text-right">
                          <span className="text-sm font-semibold text-primary">
                            {format.currencyFit(slice?.value ?? 0, 10)}
                          </span>
                          <span className="ml-1.5 text-2xs text-ink-soft">
                            {format.percent(slice?.pct ?? 0, 0)}
                          </span>
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="border-t border-line pt-3">
                <button
                  type="button"
                  className="inline-flex items-center gap-1 text-sm font-semibold text-accent-strong hover:underline"
                  onClick={() => setManagingTargets(true)}
                >
                  {t('investments.allocation.manage')}
                  <Icon name="arrow_forward" size={16} />
                </button>
              </div>
            </div>
          </section>
        )}
      </Async>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="flex flex-col rounded-2xl border border-line bg-surface p-6 shadow-sm lg:col-span-8">
          <div className="flex flex-col justify-between gap-4 pb-4 sm:flex-row sm:items-center">
            <div>
              <h2 className="text-md font-semibold text-primary">
                {t('investments.holdings.title')}
              </h2>
              <p className="text-sm text-ink-muted">{t('investments.holdings.subtitle')}</p>
            </div>
            <div className="flex items-center gap-2">
              <div
                className="segmented"
                role="group"
                aria-label={t('investments.holdings.filterAria')}
              >
                {HOLDING_FILTERS.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    className={`segmented__item ${
                      filter === option.value ? 'segmented__item--active' : ''
                    }`}
                    aria-pressed={filter === option.value}
                    onClick={() => setFilter(option.value)}
                  >
                    {option.value === 'all'
                      ? t(option.labelKey, { count: holdings.length })
                      : t(option.labelKey)}
                  </button>
                ))}
              </div>
              <button
                type="button"
                className="icon-btn"
                aria-label={t('investments.holdings.export')}
                disabled={exporting}
                onClick={() => void downloadCsv()}
              >
                <Icon name="download" size={20} />
              </button>
            </div>
          </div>

          <Async query={holdingsQuery} minHeight={220}>
            {() =>
              visibleHoldings.length === 0 ? (
                <p className="empty-note">
                  {holdings.length === 0
                    ? t('investments.holdings.empty')
                    : t('investments.holdings.emptyFilter')}
                </p>
              ) : (
                <div className="scroll-slim -mx-6 overflow-x-auto px-6">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="bg-surface-low text-2xs font-semibold tracking-wider text-ink-muted uppercase">
                        <th className="rounded-l-lg px-2 py-3">
                          {t('investments.holdings.column.asset')}
                        </th>
                        <th className="px-2 py-3 text-right">
                          {t('investments.holdings.column.shares')}
                        </th>
                        <th className="px-2 py-3 text-right">
                          {t('investments.holdings.column.avgCost')}
                        </th>
                        <th className="px-2 py-3 text-right">
                          {t('investments.holdings.column.price')}
                        </th>
                        <th className="px-2 py-3 text-right">
                          {t('investments.holdings.column.value')}
                        </th>
                        <th className="rounded-r-lg px-2 py-3 text-right">
                          {t('investments.holdings.column.return')}
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line-soft text-primary">
                      {visibleHoldings.map((holding) => (
                        <tr key={holding.id} className="transition-colors hover:bg-bg">
                          <td className="px-2 py-3.5">
                            <div className="flex items-center gap-3">
                              <span className="grid size-8 shrink-0 place-items-center rounded-lg border border-accent/20 bg-accent/10 text-2xs font-semibold text-accent-strong">
                                {holding.ticker.slice(0, 4)}
                              </span>
                              <div className="min-w-0">
                                <span className="block truncate text-sm font-medium text-primary">
                                  {holding.name}
                                </span>
                                <span className="block text-2xs text-ink-soft">
                                  {t(`investments.type.${holding.asset_type}`)}
                                  {holding.is_watchlist
                                    ? ` • ${t('investments.holdings.watchlistBadge')}`
                                    : ''}
                                </span>
                              </div>
                            </div>
                          </td>
                          <td className="num px-2 py-3.5 text-right text-base">
                            {holding.shares.toLocaleString(undefined, {
                              maximumFractionDigits: 4,
                            })}
                          </td>
                          <td className="num px-2 py-3.5 text-right text-base text-ink-muted">
                            {format.currency(holding.avg_cost)}
                          </td>
                          <td className="num px-2 py-3.5 text-right text-base font-medium">
                            {format.currency(holding.current_price)}
                          </td>
                          <td className="num px-2 py-3.5 text-right text-sm font-semibold">
                            {format.currency(holding.total_value)}
                          </td>
                          <td className="px-2 py-3.5 text-right">
                            <span
                              className={`pill ${
                                holding.return_pct === null || holding.return_pct === undefined
                                  ? 'pill--neutral'
                                  : holding.return_amount >= 0
                                    ? 'pill--positive'
                                    : 'pill--negative'
                              }`}
                            >
                              {holding.return_pct === null || holding.return_pct === undefined
                                ? t('investments.holdings.noReturn')
                                : `${format.signed(holding.return_amount)} (${format.percent(holding.return_pct)})`}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )
            }
          </Async>

          <div className="flex items-center justify-between border-t border-line pt-4 text-ink-muted">
            <span className="text-sm">
              {t('investments.holdings.showing', {
                shown: visibleHoldings.length,
                total: holdings.length,
              })}
            </span>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-2xl border border-line bg-surface p-6 shadow-sm lg:col-span-4">
          <div>
            <div className="flex items-center justify-between pb-4">
              <div className="segmented" role="group" aria-label={t('investments.movers.title')}>
                <button
                  type="button"
                  className={`segmented__item ${moverMode === 'movers' ? 'segmented__item--active' : ''}`}
                  aria-pressed={moverMode === 'movers'}
                  onClick={() => setMoverMode('movers')}
                >
                  {t('investments.movers.title')}
                </button>
                <button
                  type="button"
                  className={`segmented__item ${moverMode === 'watchlist' ? 'segmented__item--active' : ''}`}
                  aria-pressed={moverMode === 'watchlist'}
                  onClick={() => setMoverMode('watchlist')}
                >
                  {t('investments.movers.watchlist')}
                </button>
              </div>
              <span className="text-2xs text-ink-soft">{t('investments.movers.today')}</span>
            </div>

            <Async query={moversQuery} minHeight={200}>
              {(data) =>
                data.items.length === 0 ? (
                  <p className="empty-note">{t('investments.movers.empty')}</p>
                ) : (
                  <ul className="flex flex-col gap-2">
                    {data.items.map((mover) => (
                      <MoverRow key={mover.id} mover={mover} />
                    ))}
                  </ul>
                )
              }
            </Async>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <span className="inline-flex items-center gap-1.5 text-sm text-ink-soft">
              <span
                className={`size-1.5 rounded-full ${
                  summaryQuery.data?.source === 'cache' ? 'bg-ink-soft' : 'bg-secondary'
                }`}
              />
              {summaryQuery.data?.source === 'cache' && summaryQuery.data.updated_at
                ? t('investments.movers.syncCached', {
                    time: format.dateTime(summaryQuery.data.updated_at),
                  })
                : t('investments.movers.syncLive')}
            </span>
            <button
              type="button"
              className="inline-flex items-center gap-1 text-sm font-semibold text-accent-strong hover:underline"
              onClick={() => setManagingWatchlist(true)}
            >
              {t('investments.movers.manage')}
              <Icon name="tune" size={16} />
            </button>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm">
        <div className="flex items-center justify-between pb-4">
          <div>
            <h2 className="text-md font-semibold text-primary">
              {t('investments.activity.title')}
            </h2>
            <p className="text-sm text-ink-muted">{t('investments.activity.subtitle')}</p>
          </div>
        </div>

        <Async query={activityQuery} minHeight={160}>
          {(items) =>
            items.length === 0 ? (
              <p className="empty-note">{t('investments.activity.empty')}</p>
            ) : (
              <ul className="flex flex-col gap-2.5">
                {items.map((item) => {
                  const inflow = INFLOW_ACTIONS.includes(item.action);
                  return (
                    <li
                      key={item.id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-line-soft bg-bg p-3.5 transition-colors hover:border-line"
                    >
                      <div className="flex min-w-0 items-center gap-3.5">
                        <span
                          className={`grid size-9 shrink-0 place-items-center rounded-full ${
                            inflow
                              ? 'bg-secondary/10 text-positive'
                              : 'bg-accent/10 text-accent-strong'
                          }`}
                        >
                          <Icon name={ACTIVITY_ICON[item.action]} size={20} />
                        </span>
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-primary">
                              {t(`investments.activity.action.${item.action}`)}
                            </span>
                            {item.label && <span className="chip">{item.label}</span>}
                          </div>
                          <span className="num block truncate text-2xs text-ink-soft">
                            {item.ticker
                              ? t('investments.activity.detail', {
                                  ticker: item.ticker,
                                  shares: item.shares.toLocaleString(undefined, {
                                    maximumFractionDigits: 4,
                                  }),
                                  price: format.currency(item.price),
                                })
                              : (item.status ?? '')}
                          </span>
                        </div>
                      </div>
                      <div className="flex items-center gap-6">
                        <span className="num hidden text-2xs text-ink-soft md:inline">
                          {format.dateTime(item.executed_at)}
                        </span>
                        <div className="text-right">
                          <span
                            className={`num block text-sm font-semibold ${
                              inflow ? 'text-positive' : 'text-primary'
                            }`}
                          >
                            {format.signed(item.total)}
                          </span>
                          {item.status && (
                            <span className="block text-2xs text-ink-soft">{item.status}</span>
                          )}
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )
          }
        </Async>
      </section>

      {adding && (
        <AddHoldingModal
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            setMessage({ tone: 'positive', text: t('investments.saved') });
            reloadAll();
          }}
        />
      )}
      {managingTargets && allocationQuery.data && (
        <TargetWeightsModal
          allocation={allocationQuery.data}
          onClose={() => setManagingTargets(false)}
          onSaved={() => {
            setManagingTargets(false);
            setMessage({ tone: 'positive', text: t('investments.targets.saved') });
            allocationQuery.reload();
          }}
        />
      )}
      {managingWatchlist && (
        <WatchlistModal
          holdings={holdings}
          onClose={() => setManagingWatchlist(false)}
          onSaved={reloadAll}
        />
      )}
    </div>
  );
}

function MoverRow({ mover }: { mover: Mover }) {
  const { t, format } = useI18n();
  const up = (mover.change_pct ?? 0) >= 0;
  const tone = up ? UP : DOWN;

  return (
    <li className="flex items-center justify-between gap-3 rounded-lg border border-line-soft bg-bg p-3 transition-colors hover:border-line">
      <div className="flex min-w-0 items-center gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-lg border border-line bg-surface text-2xs font-semibold text-primary">
          {mover.ticker.slice(0, 4)}
        </span>
        <div className="min-w-0">
          <span className="block truncate text-sm font-medium text-primary">{mover.name}</span>
          <span className="num block text-2xs text-ink-muted">{format.currency(mover.price)}</span>
        </div>
      </div>
      <Sparkline points={mover.sparkline} tone={tone} />
      <span
        className={`pill ${
          mover.change_pct === null ? 'pill--neutral' : up ? 'pill--positive' : 'pill--negative'
        }`}
        aria-label={
          mover.change_pct === null
            ? t('investments.movers.noChange')
            : t('investments.movers.changeAria', {
                ticker: mover.ticker,
                pct: format.percent(Math.abs(mover.change_pct)),
              })
        }
      >
        {mover.change_pct === null
          ? t('investments.movers.noChange')
          : format.percent(mover.change_pct)}
      </span>
    </li>
  );
}
