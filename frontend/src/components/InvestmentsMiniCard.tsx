import { useState } from 'react';
import type { HoldingPreview, InvestmentsPreview } from '../api/types';
import { useI18n } from '../lib/i18n';
import { Icon } from './Icon';

/** Up is emerald, down is rose — the same pairing used elsewhere for money in/out. */
const UP = '#10b981';
const DOWN = '#ef4444';

type ListMode = 'movers' | 'watchlist';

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

function HoldingRow({ holding, ariaLabel }: { holding: HoldingPreview; ariaLabel: string }) {
  const { t, format } = useI18n();
  const up = (holding.change_pct ?? 0) >= 0;
  const tone = up ? UP : DOWN;

  return (
    <li className="flex items-center gap-3 border-b border-line-soft py-2.5 last:border-b-0">
      <span className="grid size-9 shrink-0 place-items-center rounded-xl border border-line bg-surface-low text-2xs font-bold text-primary">
        {holding.ticker.slice(0, 4)}
      </span>
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="truncate text-md font-semibold text-primary">{holding.name}</span>
        <span className="truncate text-2xs text-ink-soft">
          {t('dashboard.investments.ticker', { ticker: holding.ticker })}
        </span>
      </span>
      <Sparkline points={holding.sparkline} tone={tone} />
      <span className="num shrink-0 text-sm font-semibold text-primary">
        {format.currency(holding.price)}
      </span>
      <span
        className={`pill ${holding.change_pct === null ? 'pill--neutral' : up ? 'pill--positive' : 'pill--negative'}`}
        aria-label={ariaLabel}
      >
        {holding.change_pct === null
          ? t('dashboard.investments.noChange')
          : format.percent(Math.abs(holding.change_pct))}
        {holding.change_pct !== null && (
          <Icon name={up ? 'arrow_upward' : 'arrow_downward'} size={12} />
        )}
      </span>
    </li>
  );
}

export function InvestmentsMiniCard({ preview }: { preview: InvestmentsPreview }) {
  const { t, format } = useI18n();
  const [mode, setMode] = useState<ListMode>('movers');

  const holdings = mode === 'movers' ? preview.movers : preview.watchlist;
  const isEmpty = preview.movers.length === 0 && preview.watchlist.length === 0;

  return (
    <section className="card flex flex-col">
      <div className="card__head items-center">
        <div>
          <h2 className="card__title">{t('dashboard.investments.title')}</h2>
          <p className="card__sub">{t('dashboard.investments.subtitle')}</p>
        </div>
        <div className="flex flex-col items-end gap-1">
          <span className="text-2xs font-semibold tracking-wide text-ink-soft uppercase">
            {t('dashboard.investments.portfolioValue')}
          </span>
          <span className="num text-2xl font-semibold text-primary">
            {format.currency(preview.total_portfolio_value)}
          </span>
        </div>
      </div>

      <div className="mb-2 flex items-center justify-between gap-2">
        <div className="segmented" role="group" aria-label={t('dashboard.investments.listsAria')}>
          <button
            type="button"
            className={`segmented__item ${mode === 'movers' ? 'segmented__item--active' : ''}`}
            aria-pressed={mode === 'movers'}
            onClick={() => setMode('movers')}
          >
            {t('dashboard.investments.movers')}
          </button>
          <button
            type="button"
            className={`segmented__item ${mode === 'watchlist' ? 'segmented__item--active' : ''}`}
            aria-pressed={mode === 'watchlist'}
            onClick={() => setMode('watchlist')}
          >
            {t('dashboard.investments.watchlist')}
          </button>
        </div>
      </div>

      {isEmpty ? (
        <div className="flex flex-col items-start gap-2 py-4">
          <Icon name="trending_up" size={28} className="text-ink-soft" />
          <p className="text-ink-muted">{t('dashboard.investments.empty')}</p>
        </div>
      ) : holdings.length === 0 ? (
        <p className="empty-note">{t('dashboard.investments.emptyList')}</p>
      ) : (
        <ul className="flex flex-col">
          {holdings.map((holding) => (
            <HoldingRow
              key={`${holding.ticker}-${holding.asset_type}`}
              holding={holding}
              ariaLabel={
                holding.change_pct === null
                  ? t('dashboard.investments.noChangeAria', { ticker: holding.ticker })
                  : t('dashboard.investments.changeAria', {
                      ticker: holding.ticker,
                      pct: format.percent(Math.abs(holding.change_pct)),
                    })
              }
            />
          ))}
        </ul>
      )}
    </section>
  );
}
