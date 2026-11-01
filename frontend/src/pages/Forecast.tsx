import { ApiError } from '../api/client';
import type { Forecast as ForecastData } from '../api/types';
import { Async } from '../components/Async';
import { BacktestTable } from '../components/BacktestTable';
import { Icon } from '../components/Icon';
import { ReliabilityPill } from '../components/ReliabilityPill';
import { useForecast } from '../hooks/useForecast';
import { useI18n, useFormat, useT } from '../lib/i18n';

function Tile({
  label,
  value,
  hint,
  emphasis = false,
}: {
  label: string;
  value: number;
  hint: string;
  emphasis?: boolean;
}) {
  const format = useFormat();
  return (
    <div className={`card flex flex-col gap-1 ${emphasis ? 'border-blue-200 bg-blue-50' : ''}`}>
      <span className="metric__label">{label}</span>
      <span className="text-5xl leading-10 font-semibold tracking-tight text-primary">
        {format.currency(value)}
      </span>
      <span className="card__sub">{hint}</span>
    </div>
  );
}

function ForecastView({ forecast }: { forecast: ForecastData }) {
  const { t, format } = useI18n();
  return (
    <>
      <section className="card flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-1.5">
            <ReliabilityPill reliability={forecast.reliability} />
          </div>
          <h2 className="card__title">{format.month(forecast.target_month, 'long')}</h2>
          <p className="card__sub">{t('forecast.expectedTotal')}</p>
        </div>
        <dl className="flex flex-wrap gap-8">
          <div>
            <dt className="text-xs text-ink-soft">{t('forecast.historyUsed')}</dt>
            <dd className="text-2xl font-semibold tabular-nums text-primary">
              {t('forecast.months', { count: forecast.history_months })}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-ink-soft">{t('forecast.since')}</dt>
            <dd className="text-2xl font-semibold tabular-nums text-primary">
              {format.month(forecast.history_start, 'long')}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-ink-soft">{t('forecast.rangeBasedOn')}</dt>
            <dd className="text-2xl font-semibold tabular-nums text-primary">
              {t(`forecast.method.${forecast.method}`)}
            </dd>
          </div>
        </dl>
      </section>

      <section
        className="grid grid-cols-3 gap-4 max-[720px]:grid-cols-1"
        aria-label={t('forecast.scenariosAria')}
      >
        <Tile
          label={t('forecast.optimistic')}
          value={forecast.optimistic}
          hint={t('forecast.optimisticHint')}
        />
        <Tile
          label={t('forecast.baseline')}
          value={forecast.baseline}
          hint={t('forecast.baselineHint')}
          emphasis
        />
        <Tile
          label={t('forecast.conservative')}
          value={forecast.conservative}
          hint={t('forecast.conservativeHint')}
        />
      </section>

      {forecast.warning && (
        <section
          className="flex items-start gap-3 rounded-2xl border border-warning-line bg-warning-bg px-4 py-3.5"
          aria-label={t('forecast.warningAria')}
        >
          <Icon name="warning" size={20} className="text-amber-600" />
          <p className="text-base text-ink-muted">{forecast.warning}</p>
        </section>
      )}

      <BacktestTable
        perModel={forecast.backtest.per_model}
        selected={forecast.selected_model}
        errorsUsed={forecast.backtest.residuals_used}
      />
    </>
  );
}

function NotEnoughData({ message }: { message: string }) {
  const t = useT();
  return (
    <section className="card flex flex-col items-start gap-2">
      <Icon name="trending_up" size={32} className="text-ink-soft" />
      <h2 className="card__title">{t('forecast.notEnough')}</h2>
      <p className="text-ink-muted">{message}</p>
    </section>
  );
}

export default function Forecast() {
  const t = useT();
  const query = useForecast();
  const notEnough = query.error instanceof ApiError && query.error.code === 'INSUFFICIENT_DATA';

  return (
    <div className="flex flex-col gap-4">
      <section className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-4xl leading-9 font-semibold tracking-tight text-primary">
            {t('forecast.title')}
          </h1>
          <p className="text-ink-muted">{t('forecast.subtitle')}</p>
        </div>
        <button type="button" className="btn shrink-0" onClick={query.reload}>
          <Icon name="refresh" size={16} /> {t('forecast.recalculate')}
        </button>
      </section>
      {notEnough ? (
        <NotEnoughData message={query.error?.message ?? ''} />
      ) : (
        <Async query={query} minHeight={320} className="flex flex-col gap-4">
          {(forecast) => <ForecastView forecast={forecast} />}
        </Async>
      )}
    </div>
  );
}
