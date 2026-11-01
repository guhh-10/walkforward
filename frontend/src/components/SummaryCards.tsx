import type { ReactNode } from 'react';
import type { MonthlySummary } from '../api/types';
import { useI18n } from '../lib/i18n';
import { computeDelta, savingsRate, type Delta } from '../lib/metrics';
import { Icon } from './Icon';

interface MetricCardProps {
  label: string;
  icon: string;
  iconTone: 'positive' | 'neutral';
  value: string;
  valueTone?: 'positive' | 'negative';
  children: ReactNode;
}

function MetricCard({ label, icon, iconTone, value, valueTone, children }: MetricCardProps) {
  const valueColor =
    valueTone === 'positive'
      ? 'text-positive'
      : valueTone === 'negative'
        ? 'text-negative'
        : 'text-primary';

  return (
    <div className="flex flex-col justify-between gap-2 rounded-2xl border border-line bg-surface p-4 shadow-sm transition-shadow hover:shadow-md">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-ink-soft">{label}</span>
        <Icon
          name={icon}
          size={18}
          className={iconTone === 'positive' ? 'text-emerald-600' : 'text-ink-soft'}
        />
      </div>
      <div className={`text-5xl font-semibold tracking-tight ${valueColor}`}>{value}</div>
      <div>{children}</div>
    </div>
  );
}

function DeltaPill({ delta, goodWhen }: { delta: Delta | null; goodWhen: 'up' | 'down' }) {
  const { t, format } = useI18n();
  if (!delta)
    return <span className="pill pill--neutral">{t('summary.comparisonUnavailable')}</span>;

  const icon = delta.diff > 0 ? 'arrow_upward' : delta.diff < 0 ? 'arrow_downward' : 'remove';
  let tone = 'neutral';
  if (delta.diff !== 0) tone = delta.diff > 0 === (goodWhen === 'up') ? 'positive' : 'warning';
  const label =
    delta.pct === null
      ? t('summary.delta', { amount: format.signed(delta.diff) })
      : t('summary.deltaWithPct', {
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

interface SummaryCardsProps {
  summary: MonthlySummary;
  /** Previous month's summary; null while loading or if it failed to load. */
  previous: MonthlySummary | null;
}

export function SummaryCards({ summary, previous }: SummaryCardsProps) {
  const { t, format } = useI18n();
  const incomeDelta = previous ? computeDelta(summary.income, previous.income) : null;
  const expenseDelta = previous ? computeDelta(summary.expense, previous.expense) : null;
  const rate = savingsRate(summary.income, summary.net);

  return (
    <section
      className="grid grid-cols-3 gap-4 max-[720px]:grid-cols-1"
      aria-label={t('summary.aria')}
    >
      <MetricCard
        label={t('summary.income')}
        icon="south_west"
        iconTone="positive"
        value={format.currency(summary.income)}
      >
        <DeltaPill delta={incomeDelta} goodWhen="up" />
      </MetricCard>

      <MetricCard
        label={t('summary.spending')}
        icon="north_east"
        iconTone="neutral"
        value={format.currency(summary.expense)}
      >
        <DeltaPill delta={expenseDelta} goodWhen="down" />
      </MetricCard>

      <MetricCard
        label={t('summary.net')}
        icon="savings"
        iconTone="positive"
        value={format.signed(summary.net)}
        valueTone={summary.net < 0 ? 'negative' : 'positive'}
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
