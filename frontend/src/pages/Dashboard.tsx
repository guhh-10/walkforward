import { useState } from 'react';
import { Async } from '../components/Async';
import { CategoryBreakdown } from '../components/CategoryBreakdown';
import { ForecastBar } from '../components/ForecastBar';
import { Icon } from '../components/Icon';
import { RecentActivity } from '../components/RecentActivity';
import { ReviewCard } from '../components/ReviewCard';
import { SummaryCards } from '../components/SummaryCards';
import { TrendChart } from '../components/TrendChart';
import { useForecast } from '../hooks/useForecast';
import { useMonthlySummary, useTrends } from '../hooks/useSummary';
import { useRecentTransactions } from '../hooks/useTransactions';
import { shiftMonth } from '../lib/format';
import { useI18n, useT } from '../lib/i18n';
import type { Horizon } from '../lib/metrics';

/** Picks the `dashboard.greeting` key for the current time of day. */
function dayPart(): 'morning' | 'afternoon' | 'evening' {
  const hour = new Date().getHours();
  if (hour < 12) return 'morning';
  if (hour < 18) return 'afternoon';
  return 'evening';
}

/** Shown when the forecast cannot be produced (e.g. not enough history yet). */
function ForecastUnavailable({ error }: { error: Error }) {
  const t = useT();
  return (
    <section
      className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-2xl border border-line bg-surface-low px-4 py-3"
      aria-label={t('dashboard.forecastAria')}
    >
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-2">
        <Icon name="trending_up" size={18} className="text-ink-soft" />
        <span className="text-2xs font-semibold tracking-wide text-ink-soft uppercase">
          {t('dashboard.forecastLabel')}
        </span>
        <span className="text-xs font-medium text-ink-muted">{error.message}</span>
      </div>
      <a
        className="inline-flex items-center gap-1 text-xs font-semibold whitespace-nowrap text-accent no-underline hover:underline"
        href="#forecast"
      >
        {t('dashboard.forecastDetails')}
        <Icon name="arrow_forward" size={16} />
      </a>
    </section>
  );
}

export default function Dashboard({ month }: { month: string }) {
  const { t, format } = useI18n();
  const [horizon, setHorizon] = useState<Horizon>(6);

  const summary = useMonthlySummary(month);
  const previous = useMonthlySummary(shiftMonth(month, -1));
  const trends = useTrends(horizon);
  const recent = useRecentTransactions(5);
  const forecast = useForecast();

  return (
    <div className="flex flex-col gap-4">
      <section>
        <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
          {t(`dashboard.greeting.${dayPart()}`)}
        </h1>
        <p className="text-ink-muted">
          {t('dashboard.subtitle', { month: format.month(month, 'long') })}
        </p>
      </section>

      <ReviewCard />

      <Async query={summary} minHeight={140}>
        {(data) => (
          <SummaryCards summary={data} previous={previous.loading ? null : previous.data} />
        )}
      </Async>

      {forecast.data !== null ? (
        <ForecastBar forecast={forecast.data} />
      ) : (
        forecast.error && <ForecastUnavailable error={forecast.error} />
      )}

      <div className="grid grid-cols-[2fr_1fr] gap-4 max-[1100px]:grid-cols-1">
        <Async query={trends} minHeight={380} className="flex flex-col">
          {(points) => (
            <TrendChart
              points={points}
              selectedMonth={month}
              horizon={horizon}
              onHorizonChange={setHorizon}
            />
          )}
        </Async>
        <Async query={summary} minHeight={380} className="flex flex-col">
          {(data) => <CategoryBreakdown summary={data} />}
        </Async>
      </div>

      <Async query={recent} minHeight={200}>
        {(page) => <RecentActivity page={page} />}
      </Async>
    </div>
  );
}
