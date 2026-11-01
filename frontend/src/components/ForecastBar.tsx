import type { Forecast } from '../api/types';
import { useI18n } from '../lib/i18n';
import { Icon } from './Icon';
import { ReliabilityPill } from './ReliabilityPill';

export function ForecastBar({ forecast }: { forecast: Forecast }) {
  const { t, format } = useI18n();
  return (
    <section
      className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-2xl border border-blue-200 bg-blue-50/70 px-4 py-3"
      aria-label={t('forecastBar.aria')}
    >
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-2">
        <span className="text-2xs font-semibold tracking-wide text-blue-700 uppercase">
          {t('forecastBar.label', { month: format.month(forecast.target_month, 'long') })}
        </span>
        <span className="text-xl font-bold text-slate-900">
          {format.currency(forecast.baseline)}
        </span>
        <span className="text-xs font-medium text-ink-muted">
          {t('forecastBar.range', {
            optimistic: format.currency(forecast.optimistic),
            conservative: format.currency(forecast.conservative),
          })}
        </span>
        <ReliabilityPill reliability={forecast.reliability} />
      </div>
      <a
        className="inline-flex items-center gap-1 text-xs font-semibold whitespace-nowrap text-blue-600 no-underline transition-colors hover:text-blue-800"
        href="#forecast"
      >
        {t('forecastBar.details')}
        <Icon name="arrow_forward" size={16} />
      </a>
    </section>
  );
}
