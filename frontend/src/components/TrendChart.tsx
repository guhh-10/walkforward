import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { TrendPoint } from '../api/types';
import { currentMonth } from '../lib/format';
import { useI18n } from '../lib/i18n';
import { HORIZONS, toChartRows, type ChartRow, type Horizon } from '../lib/metrics';
import { COLORS } from '../lib/palette';

interface ChartTooltipProps {
  active?: boolean;
  payload?: readonly { payload?: ChartRow }[];
}

function ChartTooltip({ active, payload }: ChartTooltipProps) {
  const { t, format } = useI18n();
  const row = payload?.[0]?.payload;
  if (!active || !row) return null;

  return (
    <div className="min-w-44 rounded-xl border border-line bg-surface p-2.5 text-sm shadow-lg">
      <div className="mb-1 flex items-center gap-2 font-semibold text-primary">
        {format.month(row.month, 'long')}
        {row.partial && <span className="pill pill--neutral">{t('trend.inProgress')}</span>}
      </div>
      <div className="flex items-center gap-2">
        <span className="size-2.5 rounded-full" style={{ background: COLORS.income }} />
        <span>{t('trend.income')}</span>
        <strong className="ml-auto tabular-nums">{format.currency(row.income)}</strong>
      </div>
      <div className="flex items-center gap-2">
        <span className="size-2.5 rounded-full" style={{ background: COLORS.spending }} />
        <span>{t('trend.spending')}</span>
        <strong className="ml-auto tabular-nums">{format.currency(row.expense)}</strong>
      </div>
    </div>
  );
}

interface TrendChartProps {
  points: TrendPoint[];
  selectedMonth: string;
  horizon: Horizon;
  onHorizonChange: (horizon: Horizon) => void;
}

export function TrendChart({ points, selectedMonth, horizon, onHorizonChange }: TrendChartProps) {
  const { t, format } = useI18n();
  const rows = toChartRows(points, currentMonth());
  const partialRow = rows.find((r) => r.partial) ?? null;
  const isEmpty = points.every((p) => p.income === 0 && p.expense === 0);
  const selectedInRange = points.some((p) => p.month === selectedMonth);

  return (
    <div className="card flex flex-1 flex-col">
      <div className="card__head">
        <div>
          <h2 className="card__title">{t('trend.title')}</h2>
          <p className="card__sub">{t('trend.subtitle', { count: horizon })}</p>
        </div>
        <div
          className="flex gap-1 rounded-xl bg-surface-low p-1"
          role="group"
          aria-label={t('trend.timeRange')}
        >
          {HORIZONS.map((h) => (
            <button
              key={h}
              type="button"
              className={`cursor-pointer rounded-lg border border-transparent px-3 py-1 text-xs font-medium whitespace-nowrap text-ink-soft transition-colors ${
                h === horizon
                  ? 'border-line bg-surface font-semibold text-primary shadow-sm'
                  : 'hover:text-ink'
              }`}
              aria-pressed={h === horizon}
              onClick={() => onHorizonChange(h)}
            >
              {t('trend.months', { count: h })}
            </button>
          ))}
        </div>
      </div>

      <div className="relative w-full" role="img" aria-label={t('trend.aria', { count: horizon })}>
        <ResponsiveContainer width="100%" height={260}>
          <AreaChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id="incomeFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={COLORS.income} stopOpacity={0.18} />
                <stop offset="100%" stopColor={COLORS.income} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke={COLORS.grid} strokeDasharray="4 4" vertical={false} />
            <XAxis
              dataKey="month"
              tickFormatter={(value: string) => format.month(value, 'short')}
              tick={{ fontSize: 12, fill: COLORS.axis }}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tickFormatter={(value: number) => format.compact(value)}
              tick={{ fontSize: 12, fill: COLORS.axis }}
              tickLine={false}
              axisLine={false}
              width={52}
            />
            <Tooltip content={<ChartTooltip />} />
            {selectedInRange && (
              <ReferenceLine x={selectedMonth} stroke={COLORS.marker} strokeDasharray="3 3" />
            )}
            <Area
              type="monotone"
              dataKey="incomeSolid"
              stroke={COLORS.income}
              strokeWidth={2.5}
              fill="url(#incomeFill)"
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="incomeDash"
              stroke={COLORS.income}
              strokeWidth={2.5}
              strokeDasharray="6 4"
              fill="none"
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="expenseSolid"
              stroke={COLORS.spending}
              strokeWidth={2.5}
              fill="none"
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="expenseDash"
              stroke={COLORS.spending}
              strokeWidth={2.5}
              strokeDasharray="6 4"
              fill="none"
              isAnimationActive={false}
            />
            {partialRow && (
              <>
                <ReferenceDot
                  x={partialRow.month}
                  y={partialRow.income}
                  r={5}
                  fill="#ffffff"
                  stroke={COLORS.income}
                  strokeWidth={2.5}
                />
                <ReferenceDot
                  x={partialRow.month}
                  y={partialRow.expense}
                  r={5}
                  fill="#ffffff"
                  stroke={COLORS.spending}
                  strokeWidth={2.5}
                />
              </>
            )}
          </AreaChart>
        </ResponsiveContainer>
        {isEmpty && (
          <p className="absolute inset-0 grid place-items-center bg-white/70 text-ink-soft">
            {t('trend.empty')}
          </p>
        )}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-4 border-t border-slate-100 pt-3 text-xs text-ink-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rounded-full" style={{ background: COLORS.income }} />
          {t('trend.income')}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rounded-full" style={{ background: COLORS.spending }} />
          {t('trend.spending')}
        </span>
        {partialRow && (
          <span className="inline-flex items-center gap-1.5 text-2xs text-slate-400">
            <span className="size-2.5 rounded-full border-2 border-ink-soft bg-white" />
            {t('trend.legendPartial')}
          </span>
        )}
        {selectedInRange && (
          <span className="ml-auto text-2xs text-slate-400">{t('trend.legendSelected')}</span>
        )}
      </div>
    </div>
  );
}
