import type { ReactNode } from 'react';
import type { PeriodDelta, PeriodSummary } from '../api/types';
import { useI18n } from '../lib/i18n';
import { Icon } from './Icon';

interface MetricProps {
  label: string;
  icon: string;
  iconTone: 'positive' | 'neutral';
  value: string;
  valueTone?: 'positive' | 'negative';
  delta: PeriodDelta;
  goodWhen: 'up' | 'down';
  children?: ReactNode;
}

function DeltaPill({ delta, goodWhen }: { delta: PeriodDelta; goodWhen: 'up' | 'down' }) {
  const { t, format } = useI18n();
  const icon = delta.diff > 0 ? 'arrow_upward' : delta.diff < 0 ? 'arrow_downward' : 'remove';
  let tone = 'neutral';
  if (delta.diff !== 0) tone = delta.diff > 0 === (goodWhen === 'up') ? 'positive' : 'warning';
  const label =
    delta.pct === null
      ? t('dashboard.kpi.delta', { amount: format.signed(delta.diff) })
      : t('dashboard.kpi.deltaWithPct', {
          amount: format.signed(delta.diff),
          pct: format.percent(Math.abs(delta.pct)),
        });

  return (
    <span className={`pill pill--${tone}`}>
      <Icon name={icon} size={14} />
      {label}
    </span>
  );
}

function MetricCard({
  label,
  icon,
  iconTone,
  value,
  valueTone,
  delta,
  goodWhen,
  children,
}: MetricProps) {
  const valueColor =
    valueTone === 'positive'
      ? 'text-positive'
      : valueTone === 'negative'
        ? 'text-negative'
        : 'text-primary';

  return (
    <div className="flex flex-col justify-between gap-2 rounded-2xl border border-line bg-surface p-4 shadow-sm transition-shadow hover:shadow-md">
      <div className="flex items-center justify-between">
        <span className="metric__label">{label}</span>
        <Icon
          name={icon}
          size={18}
          className={iconTone === 'positive' ? 'text-emerald-600' : 'text-ink-soft'}
        />
      </div>
      <div className={`num text-5xl font-semibold tracking-tight ${valueColor}`}>{value}</div>
      <div className="flex flex-wrap items-center gap-1.5">
        <DeltaPill delta={delta} goodWhen={goodWhen} />
        {children}
      </div>
    </div>
  );
}

/** The Dashboard's three range KPIs, each compared with the previous equal window. */
export function PeriodKpis({ summary }: { summary: PeriodSummary }) {
  const { t, format } = useI18n();
  const rate = summary.savings_rate_pct;

  return (
    <section
      className="grid grid-cols-3 gap-4 max-[900px]:grid-cols-1"
      aria-label={t('dashboard.kpi.aria')}
    >
      <MetricCard
        label={t('dashboard.kpi.moneyIn')}
        icon="south_west"
        iconTone="positive"
        value={format.currency(summary.money_in)}
        delta={summary.prev_period_deltas.money_in}
        goodWhen="up"
      />

      <MetricCard
        label={t('dashboard.kpi.moneyOut')}
        icon="north_east"
        iconTone="neutral"
        value={format.currency(summary.money_out)}
        delta={summary.prev_period_deltas.money_out}
        goodWhen="down"
      />

      <MetricCard
        label={t('dashboard.kpi.leftOver')}
        icon="savings"
        iconTone="positive"
        value={format.signed(summary.left_over)}
        valueTone={summary.left_over < 0 ? 'negative' : 'positive'}
        delta={summary.prev_period_deltas.left_over}
        goodWhen="up"
      >
        {rate === null ? (
          <span className="pill pill--neutral">{t('summary.noIncome')}</span>
        ) : (
          <span className={`pill pill--${rate >= 0 ? 'positive' : 'warning'}`}>
            <Icon name="insights" size={14} />
            {t('summary.savingsRate', { pct: format.percent(rate) })}
          </span>
        )}
      </MetricCard>
    </section>
  );
}
