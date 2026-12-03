import { useEffect, useMemo, useState } from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ApiError } from '../api/client';
import { createLifeEvent, createScenario, deleteLifeEvent } from '../api/forecast';
import type {
  ForecastHorizon,
  LifeEvent,
  MonteCarloInput,
  MonteCarloResult,
  ShortTermForecast,
  WealthSimulateInput,
  WealthSimulation,
} from '../api/types';
import { Async } from '../components/Async';
import { Icon } from '../components/Icon';
import type { Query } from '../hooks/useApi';
import {
  useLifeEvents,
  useMonteCarlo,
  useScenarios,
  useShortTermForecast,
  useWealthSimulation,
} from '../hooks/useForecast';
import { useGoals } from '../hooks/useGoals';
import { useI18n } from '../lib/i18n';
import { COLORS } from '../lib/palette';

/** The horizon pills offered by the header (§5.5.6). */
const HORIZONS: ForecastHorizon[] = ['1Y', '3Y', '5Y', '10Y', 'Retirement'];

/** The three trajectory models; conservative / optimistic shift the return ∓2pp. */
const MODELS = ['baseline', 'conservative', 'optimistic'] as const;
type ModelKey = (typeof MODELS)[number];

const MODEL_COLORS: Record<ModelKey, string> = {
  baseline: '#3b82f6',
  conservative: COLORS.marker,
  optimistic: COLORS.income,
};

const SHORT_TERM_DAYS = 90;

/** The current calendar year, resolved once so render stays pure. */
const CURRENT_YEAR = new Date().getFullYear();

interface LeverState {
  savings: number;
  ret: number;
  inflation: number;
  income: number;
}

const DEFAULT_LEVERS: LeverState = { savings: 1800, ret: 7, inflation: 2.8, income: 3.5 };

type BandView = 'mean' | 'ci95' | 'ci80';

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

function useEscape(onClose: () => void) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);
}

const INPUT_CLASS =
  'w-full rounded-xl border border-line bg-surface-low px-3 py-2 text-base text-ink outline-none transition-colors focus:border-accent disabled:opacity-55';

// --------------------------------------------------------------------------- //
// KPI cards
// --------------------------------------------------------------------------- //
type CardVariant = 'dark' | 'secondary' | 'accent' | 'plain';

function variantClass(variant: CardVariant): string {
  if (variant === 'dark') return 'dark-focal';
  if (variant === 'secondary')
    return 'rounded-xl border border-line bg-gradient-to-br from-secondary/10 to-white p-5 shadow-sm';
  if (variant === 'accent')
    return 'rounded-xl border border-line bg-gradient-to-br from-accent/10 to-white p-5 shadow-sm';
  return 'rounded-xl border border-line bg-surface p-5 shadow-sm';
}

function KpiCard({
  variant,
  label,
  value,
  hint,
  badge,
  icon,
}: {
  variant: CardVariant;
  label: string;
  value: string;
  hint: string;
  badge: string;
  icon: string;
}) {
  const dark = variant === 'dark';
  return (
    <div className={`flex flex-col justify-between ${variantClass(variant)}`}>
      <div className="flex items-start justify-between gap-2">
        <span
          className={`text-2xs font-semibold tracking-wider uppercase ${
            dark ? 'text-white/80' : 'text-ink-muted'
          }`}
        >
          {label}
        </span>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-2xs font-semibold whitespace-nowrap ${
            dark ? 'bg-secondary/25 text-white' : 'bg-surface-low text-ink'
          }`}
        >
          <Icon name={icon} size={14} />
          <span className="num">{badge}</span>
        </span>
      </div>
      <div className="mt-4">
        <div className={`num text-3xl font-bold ${dark ? 'text-white' : 'text-primary'}`}>
          {value}
        </div>
        <p className={`mt-1 text-sm ${dark ? 'text-white/80' : 'text-ink-muted'}`}>{hint}</p>
      </div>
    </div>
  );
}

function KpiRow({
  sim,
  mc,
  levers,
  horizon,
}: {
  sim: WealthSimulation;
  mc: MonteCarloResult | null;
  levers: LeverState;
  horizon: ForecastHorizon;
}) {
  const { t, format } = useI18n();
  const year = horizon === 'Retirement' ? '' : String(CURRENT_YEAR + Number(horizon.slice(0, -1)));

  return (
    <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <KpiCard
        variant="dark"
        label={t('forecastv2.kpi.netWorth')}
        value={format.currencyFit(sim.projected_net_worth, 14)}
        hint={t('forecastv2.kpi.byYear', {
          year,
          rate: format.percent(levers.ret, 1),
        })}
        badge={format.signed(sim.compounded_growth)}
        icon="trending_up"
      />
      <KpiCard
        variant="secondary"
        label={t('forecastv2.kpi.surplus')}
        value={format.signed(sim.monthly_contribution)}
        hint={t('forecastv2.kpi.surplusHint')}
        badge={t('forecastv2.kpi.horizonBadge', { horizon })}
        icon="savings"
      />
      <KpiCard
        variant="accent"
        label={t('forecastv2.kpi.retirement')}
        value={
          mc ? t('forecastv2.kpi.age', { age: mc.target_retirement_age }) : t('common.loading')
        }
        hint={
          mc
            ? t('forecastv2.kpi.retirementHint', {
                pct: format.percent(mc.confidence_index_pct, 0),
              })
            : ''
        }
        badge={
          mc
            ? t('forecastv2.kpi.swrBadge', {
                rate: format.percent(mc.safe_withdrawal_rate_pct, 2),
              })
            : ''
        }
        icon="elderly"
      />
      <KpiCard
        variant="plain"
        label={t('forecastv2.kpi.runway')}
        value={t('forecastv2.kpi.years', { years: sim.freedom_runway_years })}
        hint={t('forecastv2.kpi.runwayHint')}
        badge={t('forecastv2.kpi.safeRule')}
        icon="beach_access"
      />
    </section>
  );
}

// --------------------------------------------------------------------------- //
// Wealth & Cash Flow Trajectory
// --------------------------------------------------------------------------- //
function ToggleOutflows({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
}) {
  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={() => onChange(!checked)}
        className={`relative h-4 w-8 rounded-full transition-colors ${
          checked ? 'bg-accent' : 'bg-line'
        }`}
      >
        <span
          className={`absolute top-0.5 left-0.5 size-3 rounded-full bg-white shadow transition-transform ${
            checked ? 'translate-x-4' : ''
          }`}
        />
      </button>
      <span className="text-sm text-ink-muted">{label}</span>
    </div>
  );
}

function TrajectoryCard({
  sim,
  model,
  onModel,
  majorOutflows,
  onToggleOutflows,
  rate,
}: {
  sim: WealthSimulation;
  model: ModelKey;
  onModel: (next: ModelKey) => void;
  majorOutflows: boolean;
  onToggleOutflows: (next: boolean) => void;
  rate: number;
}) {
  const { t, format } = useI18n();

  const labels: Record<ModelKey, string> = {
    baseline: t('forecastv2.trajectory.baseline', { rate: format.percent(rate, 1) }),
    conservative: t('forecastv2.trajectory.conservative', { rate: format.percent(rate - 2, 1) }),
    optimistic: t('forecastv2.trajectory.optimistic', { rate: format.percent(rate + 2, 1) }),
  };

  const markers = useMemo(() => {
    const months = new Set(sim.points.map((point) => point.label));
    return sim.milestones.filter((item) => months.has(item.date.slice(0, 7)));
  }, [sim]);

  return (
    <div className="card flex h-full flex-col">
      <div className="flex flex-col justify-between gap-3 pb-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="card__title">{t('forecastv2.trajectory.title')}</h2>
          <p className="card__sub">{t('forecastv2.trajectory.subtitle')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <ToggleOutflows
            checked={majorOutflows}
            onChange={onToggleOutflows}
            label={t('forecastv2.trajectory.majorOutflows')}
          />
          <div className="segmented" role="group" aria-label={t('forecastv2.trajectory.modelAria')}>
            {MODELS.map((key) => (
              <button
                key={key}
                type="button"
                className={`segmented__item ${model === key ? 'segmented__item--active' : ''}`}
                aria-pressed={model === key}
                onClick={() => onModel(key)}
              >
                {labels[key]}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={sim.points} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id="trajFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={MODEL_COLORS[model]} stopOpacity={0.28} />
                <stop offset="100%" stopColor={MODEL_COLORS[model]} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke={COLORS.grid} strokeDasharray="4 4" vertical={false} />
            <XAxis
              dataKey="label"
              tickFormatter={(value: string) => format.month(value, 'long')}
              tick={{ fontSize: 11, fill: COLORS.axis }}
              tickLine={false}
              axisLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              tickFormatter={(value: number) => format.currencyFit(value, 4)}
              tick={{ fontSize: 11, fill: COLORS.axis }}
              tickLine={false}
              axisLine={false}
              width={56}
            />
            <Tooltip
              cursor={{ stroke: COLORS.axis, strokeDasharray: '3 3' }}
              contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
              labelFormatter={(value) => format.month(String(value), 'long')}
              formatter={(value, name) => [
                format.currency(Number(value)),
                labels[String(name) as ModelKey] ?? String(name),
              ]}
            />
            {markers.map((item) => (
              <ReferenceLine
                key={`${item.name}-${item.date}`}
                x={item.date.slice(0, 7)}
                stroke={COLORS.marker}
                strokeDasharray="3 3"
                label={{
                  value: item.name,
                  position: 'insideTopLeft',
                  fill: COLORS.axis,
                  fontSize: 10,
                }}
              />
            ))}
            <Area
              type="monotone"
              dataKey={model}
              stroke="none"
              fill="url(#trajFill)"
              tooltipType="none"
              isAnimationActive={false}
            />
            {MODELS.map((key) => (
              <Line
                key={key}
                type="monotone"
                dataKey={key}
                stroke={MODEL_COLORS[key]}
                strokeWidth={model === key ? 3 : 1.5}
                strokeDasharray={model === key ? undefined : '4 4'}
                strokeOpacity={model === key ? 1 : 0.7}
                dot={false}
                isAnimationActive={false}
              />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 rounded-lg border border-line bg-surface-low p-4 sm:grid-cols-3">
        <div className="flex flex-col">
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.trajectory.monthlyContribution')}
          </span>
          <span className="num mt-0.5 text-lg font-semibold text-primary">
            {format.currency(sim.monthly_contribution)}
          </span>
          <span className="mt-0.5 text-sm text-ink-muted">
            {t('forecastv2.trajectory.monthlyContributionHint')}
          </span>
        </div>
        <div className="flex flex-col">
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.trajectory.totalNetInflows')}
          </span>
          <span className="num mt-0.5 text-lg font-semibold text-primary">
            {format.currency(sim.total_net_inflows)}
          </span>
          <span className="mt-0.5 text-sm text-ink-muted">
            {t('forecastv2.trajectory.totalNetInflowsHint')}
          </span>
        </div>
        <div className="flex flex-col">
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.trajectory.compoundedGrowth')}
          </span>
          <span className="num mt-0.5 text-lg font-semibold text-positive">
            {format.signed(sim.compounded_growth)}
          </span>
          <span className="mt-0.5 text-sm text-ink-muted">
            {t('forecastv2.trajectory.compoundedGrowthHint')}
          </span>
        </div>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Scenario Levers
// --------------------------------------------------------------------------- //
function LeverSlider({
  label,
  display,
  value,
  min,
  max,
  step,
  marks,
  accent,
  onChange,
}: {
  label: string;
  display: string;
  value: number;
  min: number;
  max: number;
  step: number;
  marks: string[];
  accent: string;
  onChange: (next: number) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-medium text-ink">{label}</span>
        <span
          className="num rounded-full bg-surface-low px-2.5 py-0.5 text-2xs font-semibold"
          style={{ color: accent }}
        >
          {display}
        </span>
      </div>
      <input
        type="range"
        className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-line"
        style={{ accentColor: accent }}
        min={min}
        max={max}
        step={step}
        value={value}
        aria-label={label}
        onChange={(event) => onChange(Number(event.target.value))}
      />
      <div className="num flex justify-between text-2xs text-ink-soft">
        {marks.map((mark) => (
          <span key={mark}>{mark}</span>
        ))}
      </div>
    </div>
  );
}

function LeversCard({
  levers,
  onLever,
  onReset,
  events,
  onRemoveEvent,
  onAddEvent,
  scenarios,
  activeScenarioId,
  onSelectScenario,
}: {
  levers: LeverState;
  onLever: (patch: Partial<LeverState>) => void;
  onReset: () => void;
  events: LifeEvent[];
  onRemoveEvent: (event: LifeEvent) => void;
  onAddEvent: () => void;
  scenarios: { id: number; name: string }[];
  activeScenarioId: number | undefined;
  onSelectScenario: (id: number) => void;
}) {
  const { t, format } = useI18n();

  return (
    <div className="card flex h-full flex-col">
      <div className="flex items-center justify-between gap-2 pb-2">
        <h2 className="card__title">{t('forecastv2.levers.title')}</h2>
        <button type="button" className="btn--ghost text-sm font-semibold" onClick={onReset}>
          {t('forecastv2.reset')}
        </button>
      </div>
      <p className="card__sub mb-5">{t('forecastv2.levers.subtitle')}</p>

      {scenarios.length > 0 && (
        <label className="mb-4 flex flex-col gap-1">
          <span className="metric__label">{t('forecastv2.activeScenario')}</span>
          <select
            className="rounded-xl border border-line bg-surface-low px-3 py-1.5 text-sm text-ink outline-none focus:border-accent"
            value={activeScenarioId ?? ''}
            onChange={(event) => onSelectScenario(Number(event.target.value))}
          >
            {scenarios.map((scenario) => (
              <option key={scenario.id} value={scenario.id}>
                {scenario.name}
              </option>
            ))}
          </select>
        </label>
      )}

      <div className="flex flex-col gap-5">
        <LeverSlider
          label={t('forecastv2.levers.savings')}
          display={t('forecastv2.levers.savingsValue', { amount: format.currency(levers.savings) })}
          value={levers.savings}
          min={500}
          max={5000}
          step={50}
          marks={[format.currency(500), format.currency(2500), format.currency(5000)]}
          accent="#3b82f6"
          onChange={(savings) => onLever({ savings })}
        />
        <LeverSlider
          label={t('forecastv2.levers.return')}
          display={t('forecastv2.levers.returnValue', { pct: format.percent(levers.ret, 1) })}
          value={levers.ret}
          min={3}
          max={12}
          step={0.1}
          marks={[format.percent(3, 1), format.percent(7, 1), format.percent(12, 1)]}
          accent="#10b981"
          onChange={(ret) => onLever({ ret })}
        />
        <LeverSlider
          label={t('forecastv2.levers.inflation')}
          display={t('forecastv2.levers.inflationValue', {
            pct: format.percent(levers.inflation, 1),
          })}
          value={levers.inflation}
          min={1.5}
          max={6}
          step={0.1}
          marks={[format.percent(1.5, 1), format.percent(3, 1), format.percent(6, 1)]}
          accent="#3b82f6"
          onChange={(inflation) => onLever({ inflation })}
        />
        <LeverSlider
          label={t('forecastv2.levers.income')}
          display={t('forecastv2.levers.incomeValue', { pct: format.percent(levers.income, 1) })}
          value={levers.income}
          min={0}
          max={10}
          step={0.5}
          marks={[format.percent(0, 1), format.percent(3.5, 1), format.percent(10, 1)]}
          accent="#3b82f6"
          onChange={(income) => onLever({ income })}
        />
      </div>

      <div className="mt-6 flex flex-1 flex-col gap-3 border-t border-line pt-5">
        <div className="flex items-center justify-between">
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.levers.lifeEvents')}
          </span>
          <span className="num text-2xs text-ink-muted">
            {t('forecastv2.levers.applied', { count: events.length })}
          </span>
        </div>

        {events.length === 0 ? (
          <p className="empty-note">{t('forecastv2.levers.noLifeEvents')}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {events.map((event) => (
              <li
                key={event.id}
                className="flex items-center justify-between gap-2 rounded-lg border border-line bg-surface-low p-2.5"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <span className="grid size-7 shrink-0 place-items-center rounded-md bg-accent/10 text-accent-strong">
                    <Icon name={event.icon || 'event'} size={16} />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-primary">{event.name}</p>
                    <p className="num text-2xs text-ink-muted">
                      {t('forecastv2.levers.eventMeta', {
                        amount: format.currency(event.amount),
                        date: format.date(event.event_date),
                      })}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  className="icon-btn size-7"
                  aria-label={t('forecastv2.levers.removeEvent', { name: event.name })}
                  onClick={() => onRemoveEvent(event)}
                >
                  <Icon name="close" size={16} />
                </button>
              </li>
            ))}
          </ul>
        )}

        <button type="button" className="btn mt-auto w-full" onClick={onAddEvent}>
          <Icon name="add_circle" size={18} className="text-accent-strong" />
          {t('forecastv2.levers.addLifeEvent')}
        </button>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Short-Term Cash Flow (ARIMA cone)
// --------------------------------------------------------------------------- //
interface ConeRow {
  date: string;
  observed: number | null;
  mean: number | null;
  ci80: [number, number] | null;
  ci95: [number, number] | null;
}

function buildConeRows(data: ShortTermForecast): ConeRow[] {
  const rows: ConeRow[] = data.observed_series.map((point) => ({
    date: point.date,
    observed: point.value,
    mean: null,
    ci80: null,
    ci95: null,
  }));
  for (const point of data.forecast_series) {
    rows.push({
      date: point.date,
      observed: null,
      mean: point.mean,
      ci80: [point.ci80_low, point.ci80_high],
      ci95: [point.ci95_low, point.ci95_high],
    });
  }
  return rows;
}

function ShortTermBody({
  data,
  view,
  onView,
}: {
  data: ShortTermForecast;
  view: BandView;
  onView: (next: BandView) => void;
}) {
  const { t, format } = useI18n();
  const rows = useMemo(() => buildConeRows(data), [data]);
  const today = data.observed_series.at(-1)?.date ?? data.forecast_series[0]?.date ?? '';
  const order = data.seasonal_order
    ? `SARIMAX ${data.order.join(',')}`
    : `ARIMA(${data.order.join(',')})`;

  const views: { key: BandView; label: string }[] = [
    { key: 'mean', label: t('forecastv2.shortTerm.mean') },
    { key: 'ci95', label: t('forecastv2.shortTerm.ci95') },
    { key: 'ci80', label: t('forecastv2.shortTerm.ci80') },
  ];

  const net = data.projected_90d_net;
  const fmtOrDash = (value: number | null, digits: number): string =>
    value == null ? '–' : value.toFixed(digits);
  const metrics = data.metrics;
  const maseText = metrics?.mase != null ? metrics.mase.toFixed(2) : '–';
  const maseHint = metrics
    ? t('forecastv2.shortTerm.mapeHint', {
        wape: format.percent(metrics.wape, 1),
        origins: metrics.origins,
      })
    : t('forecastv2.shortTerm.notEnough');

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <span className="pill pill--positive">
          {t('forecastv2.shortTerm.modelBadge', {
            model: order,
            days: data.horizon_days,
          })}
        </span>
        <span className="pill pill--neutral">{t('forecastv2.shortTerm.autoBadge')}</span>
        <div className="segmented" role="group" aria-label={t('forecastv2.shortTerm.viewAria')}>
          {views.map((option) => (
            <button
              key={option.key}
              type="button"
              className={`segmented__item ${view === option.key ? 'segmented__item--active' : ''}`}
              aria-pressed={view === option.key}
              onClick={() => onView(option.key)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-lg border border-line bg-surface-low p-4 sm:grid-cols-4">
        <div>
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.shortTerm.projected90d')}
          </span>
          <div
            className={`num mt-0.5 text-lg font-semibold ${
              net >= 0 ? 'text-positive' : 'text-negative'
            }`}
          >
            {format.signed(net)}
          </div>
          <span className="text-2xs text-ink-muted">
            {t('forecastv2.shortTerm.projected90dHint')}
          </span>
        </div>
        <div>
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.shortTerm.inflow')}
          </span>
          <div className="num mt-0.5 text-lg font-semibold text-primary">
            {format.currency(data.expected_inflow)}
          </div>
          <span className="text-2xs text-ink-muted">{t('forecastv2.shortTerm.inflowHint')}</span>
        </div>
        <div>
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.shortTerm.outflow')}
          </span>
          <div className="num mt-0.5 text-lg font-semibold text-primary">
            {format.currency(-Math.abs(data.expected_outflow))}
          </div>
          <span className="text-2xs text-ink-muted">{t('forecastv2.shortTerm.outflowHint')}</span>
        </div>
        <div>
          <span className="text-2xs font-semibold tracking-wider text-ink-soft uppercase">
            {t('forecastv2.shortTerm.mape')}
          </span>
          <div className="num mt-0.5 text-lg font-semibold text-accent-strong">
            {t('forecastv2.shortTerm.mapeUnit', { pct: maseText })}
          </div>
          <span className="text-2xs text-ink-muted">{maseHint}</span>
        </div>
      </div>

      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id="ci95Grad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#3b82f6" stopOpacity={0.16} />
                <stop offset="50%" stopColor="#10b981" stopOpacity={0.06} />
                <stop offset="100%" stopColor="#3b82f6" stopOpacity={0.16} />
              </linearGradient>
              <linearGradient id="ci80Grad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#10b981" stopOpacity={0.22} />
                <stop offset="100%" stopColor="#3b82f6" stopOpacity={0.1} />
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
            />
            <YAxis
              tickFormatter={(value: number) => format.currencyFit(value, 4)}
              tick={{ fontSize: 11, fill: COLORS.axis }}
              tickLine={false}
              axisLine={false}
              width={56}
            />
            <Tooltip
              cursor={{ stroke: COLORS.axis, strokeDasharray: '3 3' }}
              contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
              labelFormatter={(value) => format.date(String(value))}
              formatter={(value, name) => [
                format.currency(Number(value)),
                name === 'observed'
                  ? t('forecastv2.shortTerm.observed')
                  : t('forecastv2.shortTerm.meanLine'),
              ]}
            />
            <ReferenceLine
              x={today}
              stroke={COLORS.marker}
              strokeDasharray="3 3"
              label={{
                value: t('forecastv2.shortTerm.today'),
                position: 'insideTopRight',
                fill: COLORS.spending,
                fontSize: 10,
              }}
            />
            <Area
              dataKey={(row: ConeRow) => row.ci95}
              stroke="none"
              fill="url(#ci95Grad)"
              fillOpacity={view === 'ci95' ? 1 : 0.55}
              tooltipType="none"
              connectNulls={false}
              isAnimationActive={false}
            />
            <Area
              dataKey={(row: ConeRow) => row.ci80}
              stroke="none"
              fill="url(#ci80Grad)"
              fillOpacity={view === 'ci80' ? 1 : 0.7}
              tooltipType="none"
              connectNulls={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="observed"
              stroke={COLORS.spending}
              strokeWidth={2.5}
              strokeOpacity={view === 'mean' ? 1 : 0.5}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="mean"
              stroke="#3b82f6"
              strokeWidth={2.5}
              strokeDasharray="5 4"
              strokeOpacity={view === 'mean' ? 1 : 0.6}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
        <div className="flex flex-wrap items-center gap-4 text-xs text-ink-muted">
          <span className="flex items-center gap-1.5">
            <span className="h-0.5 w-3" style={{ background: COLORS.spending }} />
            {t('forecastv2.shortTerm.observed')}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-0.5 w-3" style={{ background: '#3b82f6' }} />
            {t('forecastv2.shortTerm.meanLine')}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-3 rounded-sm" style={{ background: 'rgba(16,185,129,0.25)' }} />
            {t('forecastv2.shortTerm.fan')}
          </span>
        </div>
        <span className="num text-2xs text-ink-soft">
          {t('forecastv2.shortTerm.footer', {
            pvalue: fmtOrDash(data.pvalue, 4),
            aic: data.aic === null ? t('forecastv2.kpi.safeRule') : data.aic.toFixed(1),
            updated: format.dateTime(data.generated_at),
          })}
        </span>
      </div>
    </div>
  );
}

function ShortTermCard({
  query,
  seasonality,
  onSeasonality,
}: {
  query: Query<ShortTermForecast>;
  seasonality: boolean;
  onSeasonality: (next: boolean) => void;
}) {
  const { t } = useI18n();
  const [view, setView] = useState<BandView>('mean');
  const notEnough = query.error instanceof ApiError && query.error.code === 'INSUFFICIENT_DATA';

  return (
    <div className="card flex flex-col">
      <div className="flex flex-col justify-between gap-3 pb-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="card__title">{t('forecastv2.shortTerm.title')}</h2>
          <p className="card__sub">{t('forecastv2.shortTerm.subtitle')}</p>
        </div>
        <button
          type="button"
          className="chip shrink-0"
          aria-pressed={seasonality}
          onClick={() => onSeasonality(!seasonality)}
        >
          <span className={`size-2 rounded-full ${seasonality ? 'bg-secondary' : 'bg-line'}`} />
          {seasonality
            ? t('forecastv2.shortTerm.seasonalityOn')
            : t('forecastv2.shortTerm.seasonalityOff')}
        </button>
      </div>

      {notEnough ? (
        <div className="flex flex-col items-start gap-1 py-8">
          <Icon name="hourglass_empty" size={28} className="text-ink-soft" />
          <h3 className="text-md font-semibold text-primary">
            {t('forecastv2.shortTerm.notEnough')}
          </h3>
          <p className="text-sm text-ink-muted">{t('forecastv2.shortTerm.notEnoughBody')}</p>
        </div>
      ) : (
        <Async query={query} minHeight={280}>
          {(data) => (
            <>
              {data.warning && (
                <p className="mb-3 text-sm text-warning" role="status">
                  {data.warning}
                </p>
              )}
              <ShortTermBody data={data} view={view} onView={setView} />
            </>
          )}
        </Async>
      )}
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Target Milestones (from the Goals domain)
// --------------------------------------------------------------------------- //
function MilestonesCard() {
  const { t, format } = useI18n();
  const query = useGoals();

  return (
    <div className="card flex flex-col">
      <div className="flex items-start justify-between gap-3 pb-3">
        <div>
          <h2 className="card__title">{t('forecastv2.milestones.title')}</h2>
          <p className="card__sub">{t('forecastv2.milestones.subtitle')}</p>
        </div>
        <a
          href="#goals"
          className="flex shrink-0 items-center gap-1 text-sm font-semibold text-accent-strong hover:underline"
        >
          {t('forecastv2.milestones.manage')}
          <Icon name="arrow_forward" size={16} />
        </a>
      </div>

      <Async query={query} minHeight={200}>
        {(data) =>
          data.goals.length === 0 ? (
            <p className="empty-note">{t('forecastv2.milestones.empty')}</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {data.goals.map((goal) => {
                const pct = Math.max(0, Math.min(goal.pct, 100));
                return (
                  <li
                    key={goal.id}
                    className="flex flex-col justify-between gap-3 rounded-lg border border-line bg-surface-low p-3.5 sm:flex-row sm:items-center"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span
                        className={`grid size-9 shrink-0 place-items-center rounded-lg ${
                          goal.on_track
                            ? 'bg-secondary/10 text-secondary-strong'
                            : 'bg-negative-bg text-negative'
                        }`}
                      >
                        <Icon name={goal.icon || 'flag'} size={18} />
                      </span>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="truncate text-sm font-semibold text-primary">
                            {goal.name}
                          </h3>
                          <span
                            className={`pill ${goal.on_track ? 'pill--positive' : 'pill--negative'}`}
                          >
                            {goal.on_track
                              ? t('goals.pacing.onTrack')
                              : t('goals.pacing.behind', {
                                  amount: format.currency(Math.abs(goal.pacing_delta)),
                                })}
                          </span>
                        </div>
                        <p className="num text-sm text-ink-muted">
                          {goal.target_date
                            ? format.date(goal.target_date)
                            : t('goals.milestones.noTargetDate')}
                        </p>
                      </div>
                    </div>
                    <div className="sm:min-w-40 sm:text-right">
                      <div className="num text-sm font-semibold text-primary">
                        {format.currencyFit(goal.current, 10)}
                      </div>
                      <div className="num text-2xs text-ink-muted">
                        {t('forecastv2.milestones.of', {
                          amount: format.currencyFit(goal.target, 12),
                        })}
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-line">
                        <span
                          className="block h-full rounded-full bg-gradient-to-r from-secondary to-accent"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )
        }
      </Async>
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Stress Test & Resilience
// --------------------------------------------------------------------------- //
function Gauge({ value }: { value: number }) {
  const width = Math.max(0, Math.min(value, 100));
  return (
    <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-line">
      <span
        className="block h-full rounded-full bg-gradient-to-r from-secondary to-accent"
        style={{ width: `${width}%` }}
      />
    </div>
  );
}

function StressCard({ query, onDeep }: { query: Query<MonteCarloResult>; onDeep: () => void }) {
  const { t, format } = useI18n();

  return (
    <div className="card flex flex-col">
      <div className="flex items-center justify-between gap-2 pb-2">
        <h2 className="card__title">{t('forecastv2.stress.title')}</h2>
        {query.data && (
          <span className="pill pill--positive">
            {t('forecastv2.stress.runs', { count: query.data.runs })}
          </span>
        )}
      </div>
      <p className="card__sub mb-4">{t('forecastv2.stress.subtitle')}</p>

      <Async query={query} minHeight={220}>
        {(mc) => (
          <div className="flex flex-1 flex-col gap-4">
            <div className="rounded-lg border border-line bg-surface-low p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium text-ink">
                  {t('forecastv2.stress.recession')}
                </span>
                <span className="num text-2xs font-semibold text-positive">
                  {t('forecastv2.stress.recessionValue', {
                    score: format.percent(mc.recession_resilience_score, 0),
                    percentile: Math.round(mc.recession_resilience_percentile),
                  })}
                </span>
              </div>
              <Gauge value={mc.recession_resilience_score} />
              <p className="mt-1.5 text-2xs text-ink-muted">
                {t('forecastv2.stress.recessionHint')}
              </p>
            </div>

            <div className="rounded-lg border border-line bg-surface-low p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium text-ink">
                  {t('forecastv2.stress.coverage')}
                </span>
                <span className="num text-2xs font-semibold text-accent-strong">
                  {t('forecastv2.stress.coverageValue', {
                    multiplier: mc.safe_floor_multiplier.toFixed(1),
                  })}
                </span>
              </div>
              <Gauge value={mc.coverage_score} />
              <p className="mt-1.5 text-2xs text-ink-muted">
                {t('forecastv2.stress.coverageHint', {
                  months: mc.emergency_coverage_months.toFixed(1),
                })}
              </p>
            </div>

            <div className="flex items-start gap-3 rounded-lg border border-line bg-surface-low p-3">
              <Icon name="verified_user" size={20} className="mt-0.5 text-positive" />
              <div>
                <h4 className="text-sm font-semibold text-primary">
                  {t('forecastv2.stress.swrTitle')}
                </h4>
                <p className="text-sm text-ink-muted">
                  {t('forecastv2.stress.swrBody', {
                    age: mc.target_retirement_age,
                    rate: format.percent(mc.safe_withdrawal_rate_pct, 2),
                    confidence: format.percent(mc.swr_confidence_pct, 1),
                  })}
                </p>
              </div>
            </div>

            <button
              type="button"
              className="btn--ghost mt-auto flex w-full items-center justify-center gap-1 text-sm font-semibold"
              onClick={onDeep}
            >
              {t('forecastv2.stress.deep')}
              <Icon name="open_in_new" size={16} />
            </button>
          </div>
        )}
      </Async>
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Monte Carlo deep analysis drawer
// --------------------------------------------------------------------------- //
function DeepDrawer({ result, onClose }: { result: MonteCarloResult; onClose: () => void }) {
  const { t, format } = useI18n();
  useEscape(onClose);

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        className="absolute inset-0 cursor-default bg-slate-900/40"
        aria-label={t('common.close')}
        onClick={onClose}
      />
      <aside
        className="animate-drawer absolute inset-y-0 right-0 flex w-full max-w-2xl flex-col border-l border-line-soft bg-bg shadow-2xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="mc-deep-title"
      >
        <header className="flex items-start justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div>
            <h2 id="mc-deep-title" className="text-2xl font-semibold tracking-tight text-primary">
              {t('forecastv2.stress.deepTitle')}
            </h2>
            <p className="card__sub mt-0.5">
              {t('forecastv2.stress.deepSubtitle', { runs: result.runs })}
            </p>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={t('common.close')}
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        </header>

        <div className="flex flex-1 flex-col gap-5 overflow-y-auto px-5 py-4">
          <div className="grid grid-cols-3 gap-3 max-[900px]:grid-cols-1">
            <div className="rounded-lg border border-line bg-negative-bg p-3">
              <span className="metric__label">{t('forecastv2.stress.p10')}</span>
              <div className="num mt-0.5 text-lg font-semibold text-negative">
                {format.currencyFit(result.p10_final, 12)}
              </div>
            </div>
            <div className="rounded-lg border border-line bg-surface p-3">
              <span className="metric__label">{t('forecastv2.stress.p50')}</span>
              <div className="num mt-0.5 text-lg font-semibold text-primary">
                {format.currencyFit(result.median_final, 12)}
              </div>
            </div>
            <div className="rounded-lg border border-line bg-positive-bg p-3">
              <span className="metric__label">{t('forecastv2.stress.p90')}</span>
              <div className="num mt-0.5 text-lg font-semibold text-positive">
                {format.currencyFit(result.p90_final, 12)}
              </div>
            </div>
          </div>

          <div>
            <h3 className="text-md font-semibold text-primary">
              {t('forecastv2.stress.distribution')}
            </h3>
            <div className="mt-2 h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart
                  data={result.distribution}
                  margin={{ top: 8, right: 16, bottom: 0, left: 0 }}
                >
                  <defs>
                    <linearGradient id="p50Fill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={COLORS.income} stopOpacity={0.3} />
                      <stop offset="100%" stopColor={COLORS.income} stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke={COLORS.grid} strokeDasharray="4 4" vertical={false} />
                  <XAxis
                    dataKey="year"
                    tick={{ fontSize: 11, fill: COLORS.axis }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <YAxis
                    tickFormatter={(value: number) => format.currencyFit(value, 4)}
                    tick={{ fontSize: 11, fill: COLORS.axis }}
                    tickLine={false}
                    axisLine={false}
                    width={56}
                  />
                  <Tooltip
                    cursor={{ stroke: COLORS.axis, strokeDasharray: '3 3' }}
                    contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
                    formatter={(value, name) => [
                      format.currency(Number(value)),
                      name === 'p10'
                        ? t('forecastv2.stress.p10')
                        : name === 'p90'
                          ? t('forecastv2.stress.p90')
                          : t('forecastv2.stress.p50'),
                    ]}
                  />
                  <Area
                    type="monotone"
                    dataKey="p50"
                    stroke={COLORS.income}
                    strokeWidth={2.5}
                    fill="url(#p50Fill)"
                    tooltipType="none"
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="p90"
                    stroke={COLORS.income}
                    strokeWidth={2}
                    strokeDasharray="4 4"
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="p10"
                    stroke={COLORS.marker}
                    strokeWidth={2}
                    strokeDasharray="4 4"
                    dot={false}
                    isAnimationActive={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="flex items-center justify-between rounded-lg border border-line bg-surface-low p-3.5">
            <span className="text-sm font-medium text-ink">
              {t('forecastv2.stress.confidence')}
            </span>
            <span className="num text-lg font-semibold text-primary">
              {format.percent(result.confidence_index_pct, 1)}
            </span>
          </div>
        </div>
      </aside>
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Modals
// --------------------------------------------------------------------------- //
function ModalShell({
  titleId,
  title,
  children,
  onClose,
}: {
  titleId: string;
  title: string;
  children: React.ReactNode;
  onClose: () => void;
}) {
  const t = useI18n().t;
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
        aria-labelledby={titleId}
      >
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h2 id={titleId} className="text-2xl font-semibold tracking-tight text-primary">
            {title}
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
        {children}
      </div>
    </div>
  );
}

function NewScenarioModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const { t } = useI18n();
  const [name, setName] = useState('');
  const [savings, setSavings] = useState('1800');
  const [ret, setRet] = useState('7');
  const [inflation, setInflation] = useState('2.8');
  const [income, setIncome] = useState('3.5');
  const [years, setYears] = useState('30');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEscape(onClose);

  async function submit() {
    if (name.trim() === '') {
      setError(t('forecastv2.scenario.errorName'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createScenario({
        name: name.trim(),
        monthly_savings: Number(savings) || 0,
        annual_return_pct: Number(ret) || 0,
        inflation_pct: Number(inflation) || 0,
        income_growth_pct: Number(income) || 0,
        horizon_years: Math.min(Math.max(Number(years) || 30, 1), 60),
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('forecastv2.scenario.errorSave'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <ModalShell
      titleId="scenario-modal-title"
      title={t('forecastv2.scenario.modalTitle')}
      onClose={onClose}
    >
      <div className="flex flex-col gap-4">
        <label className="flex flex-col gap-1">
          <span className="metric__label">{t('forecastv2.scenario.name')}</span>
          <input
            className={INPUT_CLASS}
            type="text"
            value={name}
            disabled={busy}
            placeholder={t('forecastv2.scenario.namePlaceholder')}
            onChange={(event) => setName(event.target.value)}
          />
        </label>

        <div className="grid grid-cols-2 gap-3 max-[900px]:grid-cols-1">
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('forecastv2.scenario.savings')}</span>
            <input
              className={`${INPUT_CLASS} num`}
              type="number"
              min="0"
              step="50"
              value={savings}
              disabled={busy}
              onChange={(event) => setSavings(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('forecastv2.scenario.return')}</span>
            <input
              className={`${INPUT_CLASS} num`}
              type="number"
              min="0"
              step="0.1"
              value={ret}
              disabled={busy}
              onChange={(event) => setRet(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('forecastv2.scenario.inflation')}</span>
            <input
              className={`${INPUT_CLASS} num`}
              type="number"
              min="0"
              step="0.1"
              value={inflation}
              disabled={busy}
              onChange={(event) => setInflation(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('forecastv2.scenario.income')}</span>
            <input
              className={`${INPUT_CLASS} num`}
              type="number"
              min="0"
              step="0.5"
              value={income}
              disabled={busy}
              onChange={(event) => setIncome(event.target.value)}
            />
          </label>
        </div>

        <label className="flex flex-col gap-1">
          <span className="metric__label">{t('forecastv2.scenario.years')}</span>
          <input
            className={`${INPUT_CLASS} num`}
            type="number"
            min="1"
            max="60"
            step="1"
            value={years}
            disabled={busy}
            onChange={(event) => setYears(event.target.value)}
          />
        </label>

        {error && (
          <p className="text-sm text-negative" role="alert">
            {error}
          </p>
        )}

        <button
          type="button"
          className="btn btn--primary"
          disabled={busy}
          onClick={() => void submit()}
        >
          {t('forecastv2.scenario.submit')}
        </button>
      </div>
    </ModalShell>
  );
}

function NewLifeEventModal({
  scenarioId,
  onClose,
  onSaved,
}: {
  scenarioId: number | undefined;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [name, setName] = useState('');
  const [amount, setAmount] = useState('');
  const [date, setDate] = useState(todayIso());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEscape(onClose);

  async function submit() {
    if (scenarioId === undefined) {
      setError(t('forecastv2.lifeEvent.errorScenario'));
      return;
    }
    if (name.trim() === '') {
      setError(t('forecastv2.lifeEvent.errorName'));
      return;
    }
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) {
      setError(t('forecastv2.lifeEvent.errorAmount'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createLifeEvent({
        scenario_id: scenarioId,
        name: name.trim(),
        amount: value,
        event_date: date,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : t('forecastv2.lifeEvent.errorSave'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <ModalShell
      titleId="life-event-modal-title"
      title={t('forecastv2.lifeEvent.modalTitle')}
      onClose={onClose}
    >
      <div className="flex flex-col gap-4">
        <label className="flex flex-col gap-1">
          <span className="metric__label">{t('forecastv2.lifeEvent.name')}</span>
          <input
            className={INPUT_CLASS}
            type="text"
            value={name}
            disabled={busy}
            placeholder={t('forecastv2.lifeEvent.namePlaceholder')}
            onChange={(event) => setName(event.target.value)}
          />
        </label>

        <div className="grid grid-cols-2 gap-3 max-[900px]:grid-cols-1">
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('forecastv2.lifeEvent.amount')}</span>
            <input
              className={`${INPUT_CLASS} num`}
              type="number"
              min="0"
              step="100"
              value={amount}
              disabled={busy}
              onChange={(event) => setAmount(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="metric__label">{t('forecastv2.lifeEvent.date')}</span>
            <input
              className={`${INPUT_CLASS} num`}
              type="date"
              value={date}
              disabled={busy}
              onChange={(event) => setDate(event.target.value)}
            />
          </label>
        </div>

        {error && (
          <p className="text-sm text-negative" role="alert">
            {error}
          </p>
        )}

        <button
          type="button"
          className="btn btn--primary"
          disabled={busy}
          onClick={() => void submit()}
        >
          {t('forecastv2.lifeEvent.submit')}
        </button>
      </div>
    </ModalShell>
  );
}

// --------------------------------------------------------------------------- //
// Page
// --------------------------------------------------------------------------- //
export default function Forecast() {
  const { t } = useI18n();
  const [horizon, setHorizon] = useState<ForecastHorizon>('5Y');
  const [model, setModel] = useState<ModelKey>('baseline');
  const [majorOutflows, setMajorOutflows] = useState(true);
  const [seasonality, setSeasonality] = useState(true);
  const [levers, setLevers] = useState<LeverState>(DEFAULT_LEVERS);
  const [selectedScenarioId, setSelectedScenarioId] = useState<number | null>(null);
  const [creatingScenario, setCreatingScenario] = useState(false);
  const [addingEvent, setAddingEvent] = useState(false);
  const [deepOpen, setDeepOpen] = useState(false);

  const scenariosQuery = useScenarios();
  const scenarios = scenariosQuery.data ?? [];
  const activeScenario =
    scenarios.find((scenario) => scenario.id === selectedScenarioId) ??
    scenarios.find((scenario) => scenario.is_baseline) ??
    scenarios[0] ??
    null;
  const activeScenarioId = activeScenario?.id;

  const lifeEventsQuery = useLifeEvents(activeScenarioId);
  const lifeEvents = lifeEventsQuery.data;
  const events = useMemo(() => lifeEvents ?? [], [lifeEvents]);

  const shortTermQuery = useShortTermForecast(SHORT_TERM_DAYS, seasonality);

  const simulationInput = useMemo<WealthSimulateInput>(
    () => ({
      monthly_savings: levers.savings,
      annual_return_pct: levers.ret,
      inflation_pct: levers.inflation,
      income_growth_pct: levers.income,
      horizon,
      include_major_outflows: majorOutflows,
      life_events: events.map((event) => ({
        name: event.name,
        icon: event.icon,
        amount: event.amount,
        event_date: event.event_date,
        is_enabled: event.is_enabled,
      })),
    }),
    [levers, horizon, majorOutflows, events],
  );
  const simulationQuery = useWealthSimulation(simulationInput);

  const monteCarloInput = useMemo<MonteCarloInput>(
    () => ({
      monthly_savings: levers.savings,
      annual_return_pct: levers.ret,
      inflation_pct: levers.inflation,
      runs: 1000,
    }),
    [levers],
  );
  const monteCarloQuery = useMonteCarlo(monteCarloInput);

  function patchLevers(patch: Partial<LeverState>) {
    setLevers((current) => ({ ...current, ...patch }));
  }

  async function removeEvent(event: LifeEvent) {
    await deleteLifeEvent(event.id);
    lifeEventsQuery.reload();
  }

  return (
    <div className="flex flex-col gap-3">
      <section className="hero-banner flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('forecastv2.title')}
          </h1>
          <p className="text-ink-muted">{t('forecastv2.subtitle')}</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="segmented" role="group" aria-label={t('forecastv2.horizonAria')}>
            {HORIZONS.map((option) => (
              <button
                key={option}
                type="button"
                className={`segmented__item ${horizon === option ? 'segmented__item--active' : ''}`}
                aria-pressed={horizon === option}
                onClick={() => setHorizon(option)}
              >
                {option}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="flex items-center gap-2 rounded-full bg-gradient-to-r from-primary to-accent px-4 py-2 text-sm font-semibold text-white shadow-sm transition-opacity hover:opacity-95"
            onClick={() => setCreatingScenario(true)}
          >
            <Icon name="add" size={18} />
            {t('forecastv2.newScenario')}
          </button>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <Async query={simulationQuery} minHeight={360}>
            {(sim) => (
              <TrajectoryCard
                sim={sim}
                model={model}
                onModel={setModel}
                majorOutflows={majorOutflows}
                onToggleOutflows={setMajorOutflows}
                rate={levers.ret}
              />
            )}
          </Async>
        </div>
        <div className="lg:col-span-4">
          <LeversCard
            levers={levers}
            onLever={patchLevers}
            onReset={() => setLevers(DEFAULT_LEVERS)}
            events={events}
            onRemoveEvent={(event) => void removeEvent(event)}
            onAddEvent={() => setAddingEvent(true)}
            scenarios={scenarios.map((scenario) => ({ id: scenario.id, name: scenario.name }))}
            activeScenarioId={activeScenarioId}
            onSelectScenario={setSelectedScenarioId}
          />
        </div>
      </div>

      <Async query={simulationQuery} minHeight={200}>
        {(sim) => <KpiRow sim={sim} mc={monteCarloQuery.data} levers={levers} horizon={horizon} />}
      </Async>

      <ShortTermCard
        query={shortTermQuery}
        seasonality={seasonality}
        onSeasonality={setSeasonality}
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <MilestonesCard />
        </div>
        <div className="lg:col-span-4">
          <StressCard query={monteCarloQuery} onDeep={() => setDeepOpen(true)} />
        </div>
      </div>

      {creatingScenario && (
        <NewScenarioModal
          onClose={() => setCreatingScenario(false)}
          onSaved={() => {
            setCreatingScenario(false);
            scenariosQuery.reload();
          }}
        />
      )}
      {addingEvent && (
        <NewLifeEventModal
          scenarioId={activeScenarioId}
          onClose={() => setAddingEvent(false)}
          onSaved={() => {
            setAddingEvent(false);
            lifeEventsQuery.reload();
          }}
        />
      )}
      {deepOpen && monteCarloQuery.data && (
        <DeepDrawer result={monteCarloQuery.data} onClose={() => setDeepOpen(false)} />
      )}
    </div>
  );
}
