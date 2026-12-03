import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { CashflowSeries, DashboardRange } from '../api/types';
import { useI18n } from '../lib/i18n';
import { COLORS } from '../lib/palette';
import { Icon } from './Icon';

/** `Left Over` plots the running net; `In vs. Out` plots both legs per bucket. */
export type MoneyFlowMode = 'leftover' | 'inout';

/** The ranges the Dashboard's Money Flow and KPI controls offer (§5.5.2). */
export const DASHBOARD_RANGES: DashboardRange[] = ['7D', '30D', '90D', 'YTD', '1Y'];

interface MoneyFlowChartProps {
  series: CashflowSeries;
  range: DashboardRange;
  onRangeChange: (range: DashboardRange) => void;
  mode: MoneyFlowMode;
  onModeChange: (mode: MoneyFlowMode) => void;
}

export function MoneyFlowChart({
  series,
  range,
  onRangeChange,
  mode,
  onModeChange,
}: MoneyFlowChartProps) {
  const { t, format } = useI18n();
  const nameOf = (key: string) =>
    key === 'money_in'
      ? t('dashboard.moneyFlow.moneyIn')
      : key === 'money_out'
        ? t('dashboard.moneyFlow.moneyOut')
        : t('dashboard.moneyFlow.leftOver');

  return (
    <div className="card flex flex-1 flex-col">
      <div className="card__head flex-wrap items-center">
        <div>
          <h2 className="card__title">{t('dashboard.moneyFlow.title')}</h2>
          <p className="card__sub">
            {t('dashboard.moneyFlow.subtitle', {
              from: format.date(series.date_from),
              to: format.date(series.date_to),
            })}
          </p>
        </div>
        <div className="segmented" role="group" aria-label={t('dashboard.moneyFlow.modeAria')}>
          <button
            type="button"
            className={`segmented__item ${mode === 'leftover' ? 'segmented__item--active' : ''}`}
            aria-pressed={mode === 'leftover'}
            onClick={() => onModeChange('leftover')}
          >
            {t('dashboard.moneyFlow.leftOver')}
          </button>
          <button
            type="button"
            className={`segmented__item ${mode === 'inout' ? 'segmented__item--active' : ''}`}
            aria-pressed={mode === 'inout'}
            onClick={() => onModeChange('inout')}
          >
            {t('dashboard.moneyFlow.inOut')}
          </button>
        </div>
      </div>

      <div
        className="mb-2 flex flex-wrap gap-1.5"
        role="group"
        aria-label={t('dashboard.moneyFlow.rangeAria')}
      >
        {DASHBOARD_RANGES.map((option) => (
          <button
            key={option}
            type="button"
            className={`chip ${range === option ? 'border-accent text-accent-strong' : ''}`}
            aria-pressed={range === option}
            onClick={() => onRangeChange(option)}
          >
            {option}
          </button>
        ))}
      </div>

      {series.points.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-2 py-10 text-center">
          <Icon name="show_chart" size={28} className="text-ink-soft" />
          <p className="empty-note">{t('dashboard.moneyFlow.empty')}</p>
        </div>
      ) : (
        <div className="h-56 w-full" role="img" aria-label={t('dashboard.moneyFlow.chartAria')}>
          <ResponsiveContainer width="100%" height="100%">
            {mode === 'leftover' ? (
              <AreaChart data={series.points} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="flowFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={COLORS.income} stopOpacity={0.35} />
                    <stop offset="100%" stopColor={COLORS.income} stopOpacity={0} />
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
                  tickFormatter={(value: number) => format.compact(value)}
                  tick={{ fontSize: 11, fill: COLORS.axis }}
                  tickLine={false}
                  axisLine={false}
                  width={52}
                />
                <Tooltip
                  cursor={{ stroke: COLORS.axis, strokeDasharray: '3 3' }}
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
                  labelFormatter={(value) => format.date(String(value))}
                  formatter={(value, key) => [format.currency(Number(value)), nameOf(String(key))]}
                />
                <Area
                  type="monotone"
                  dataKey="cumulative_net"
                  stroke={COLORS.income}
                  strokeWidth={2.5}
                  fill="url(#flowFill)"
                  isAnimationActive={false}
                />
              </AreaChart>
            ) : (
              <BarChart
                data={series.points}
                margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
                barGap={4}
              >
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
                  tickFormatter={(value: number) => format.compact(value)}
                  tick={{ fontSize: 11, fill: COLORS.axis }}
                  tickLine={false}
                  axisLine={false}
                  width={52}
                />
                <Tooltip
                  cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
                  labelFormatter={(value) => format.date(String(value))}
                  formatter={(value, key) => [format.currency(Number(value)), nameOf(String(key))]}
                />
                <Bar
                  dataKey="money_in"
                  name={t('dashboard.moneyFlow.moneyIn')}
                  fill={COLORS.income}
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={false}
                />
                <Bar
                  dataKey="money_out"
                  name={t('dashboard.moneyFlow.moneyOut')}
                  fill={COLORS.spending}
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
