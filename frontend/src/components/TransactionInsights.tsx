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
import type { CashflowSeries } from '../api/types';
import { useI18n } from '../lib/i18n';
import { COLORS } from '../lib/palette';

/** Safe wrapper for tooltip formatters: never throw, fall back to a readable value. */
function safeFormat(value: unknown, fallback: string): string {
  try {
    const result = Number(value);
    return Number.isFinite(result) ? String(result) : fallback;
  } catch {
    return fallback;
  }
}

interface NetChangeCardProps {
  series: CashflowSeries;
}

/** Dark focal "Net change" tile with a cumulative-net trajectory. */
export function NetChangeCard({ series }: NetChangeCardProps) {
  const { t, format } = useI18n();

  return (
    <div
      className="dark-focal flex flex-col gap-3"
      role="img"
      aria-label={t('transactions.netChange.aria')}
    >
      <div className="flex items-start justify-between gap-3">
        <span className="text-sm font-medium text-white/70">
          {t('transactions.netChange.title')}
        </span>
        <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-2xs font-semibold text-white">
          {format.date(series.date_from)} – {format.date(series.date_to)}
        </span>
      </div>

      <span className="num text-5xl leading-none font-semibold">
        {format.signed(series.total_net)}
      </span>

      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <span className="text-white/80">
          {t('transactions.netChange.moneyIn')}{' '}
          <strong className="num font-semibold">{format.currency(series.total_in)}</strong>
        </span>
        <span className="text-white/80">
          {t('transactions.netChange.moneyOut')}{' '}
          <strong className="num font-semibold">{format.currency(series.total_out)}</strong>
        </span>
      </div>

      <div className="h-28 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={series.points} margin={{ top: 6, right: 4, bottom: 0, left: 4 }}>
            <defs>
              <linearGradient id="netFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#ffffff" stopOpacity={0.35} />
                <stop offset="100%" stopColor="#ffffff" stopOpacity={0} />
              </linearGradient>
            </defs>
            <XAxis dataKey="date" hide />
            <YAxis hide domain={['auto', 'auto']} />
            <Tooltip
              // Explicit colors break inheritance from the dark card (text-white)
              // which would otherwise render white-on-white text.
              contentStyle={{
                backgroundColor: '#ffffff',
                color: '#0f172a',
                borderRadius: 12,
                border: '1px solid #e2e8f0',
                fontSize: 13,
              }}
              labelFormatter={(value) => {
                try {
                  return format.date(String(value));
                } catch {
                  return String(value);
                }
              }}
              formatter={(value) => {
                try {
                  return [
                    format.currency(Number(safeFormat(value, '0'))),
                    t('transactions.netChange.cumulative'),
                  ];
                } catch {
                  return [safeFormat(value, '—'), t('transactions.netChange.cumulative')];
                }
              }}
            />
            <Area
              type="monotone"
              dataKey="cumulative_net"
              stroke="#ffffff"
              strokeWidth={2.5}
              fill="url(#netFill)"
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

interface WeeklyFlowCardProps {
  series: CashflowSeries;
}

/** Grouped weekly bars: money in vs. money out. */
export function WeeklyFlowCard({ series }: WeeklyFlowCardProps) {
  const { t, format } = useI18n();

  return (
    <div className="card flex flex-col" role="img" aria-label={t('transactions.weekly.aria')}>
      <div className="card__head">
        <div>
          <h2 className="card__title">{t('transactions.weekly.title')}</h2>
          <p className="card__sub">{t('transactions.weekly.subtitle')}</p>
        </div>
      </div>

      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={series.points} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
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
              width={48}
            />
            <Tooltip
              cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
              contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 13 }}
              labelFormatter={(value) => format.date(String(value))}
              formatter={(value, name) => [
                format.currency(Number(value)),
                name === 'money_in'
                  ? t('transactions.netChange.moneyIn')
                  : t('transactions.netChange.moneyOut'),
              ]}
            />
            <Bar
              dataKey="money_in"
              fill={COLORS.income}
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
            <Bar
              dataKey="money_out"
              fill={COLORS.spending}
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
