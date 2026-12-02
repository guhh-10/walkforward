import { useState } from 'react';
import type { ActivityHeatmap as ActivityHeatmapData, HeatmapDay } from '../api/types';
import { useTransactionList } from '../hooks/useTransactions';
import { Async } from './Async';
import { Icon } from './Icon';
import { useI18n } from '../lib/i18n';

/** Tailwind fills for intensity 0..4, matching the quantile buckets (§4.1). */
const INTENSITY_CLASS = [
  'bg-surface-low',
  'bg-emerald-100',
  'bg-emerald-300',
  'bg-emerald-500',
  'bg-emerald-700',
];

const DAY_DETAIL_SIZE = 8;

function toIso(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${date.getFullYear()}-${month}-${day}`;
}

function shiftIso(iso: string, days: number): string {
  const [year, month, day] = iso.split('-').map(Number);
  return toIso(new Date(year, month - 1, day + days));
}

/** The busiest day in the window, so the panel opens on something worth showing. */
function busiestDay(days: HeatmapDay[], fallback: string): string {
  let best = fallback;
  let bestCount = 0;
  for (const day of days) {
    if (day.event_count > bestCount) {
      best = day.date;
      bestCount = day.event_count;
    }
  }
  return best;
}

function DayDetail({ date }: { date: string }) {
  const { t, format } = useI18n();
  const query = useTransactionList({
    from: date,
    to: date,
    page: 1,
    pageSize: DAY_DETAIL_SIZE,
  });

  return (
    <div className="flex min-h-0 flex-col">
      <div className="flex items-center justify-between gap-2 border-b border-line-soft pb-2">
        <h3 className="text-md font-semibold text-primary">{format.date(date)}</h3>
        {query.data && (
          <span className="pill pill--neutral">
            {t('dashboard.activity.count', { count: query.data.total })}
          </span>
        )}
      </div>

      <Async query={query} minHeight={160}>
        {(page) =>
          page.items.length === 0 ? (
            <p className="empty-note">{t('dashboard.activity.panelEmpty')}</p>
          ) : (
            <ul className="scroll-slim flex max-h-72 flex-col overflow-y-auto">
              {page.items.map((txn) => {
                const isIncome = txn.type === 'income';
                return (
                  <li
                    key={txn.id}
                    className="flex items-center gap-2.5 border-b border-line-soft py-2 last:border-b-0"
                  >
                    <span
                      className={`grid size-7 shrink-0 place-items-center rounded-lg border ${
                        isIncome
                          ? 'border-positive-line bg-positive-bg text-positive'
                          : 'border-neutral-line bg-neutral-bg text-neutral'
                      }`}
                    >
                      <Icon name={isIncome ? 'south_west' : 'north_east'} size={14} />
                    </span>
                    <span className="flex min-w-0 flex-1 flex-col">
                      <span className="truncate text-sm font-semibold text-primary">
                        {txn.description}
                      </span>
                      <span className="truncate text-2xs text-ink-soft">{txn.category_name}</span>
                    </span>
                    <span
                      className={`num shrink-0 text-sm font-semibold ${
                        isIncome ? 'text-positive' : 'text-primary'
                      }`}
                    >
                      {format.signed(isIncome ? txn.amount : -txn.amount)}
                    </span>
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

export function ActivityHeatmap({ heatmap }: { heatmap: ActivityHeatmapData }) {
  const { t, format } = useI18n();
  const [selected, setSelected] = useState(() => busiestDay(heatmap.days, heatmap.date_to));

  // The grid is a plain calendar: whole weeks of seven days, padded at both ends.
  const offset = new Date(
    Number(heatmap.date_from.slice(0, 4)),
    Number(heatmap.date_from.slice(5, 7)) - 1,
    Number(heatmap.date_from.slice(8, 10)),
  ).getDay();
  const trailing = (7 - ((offset + heatmap.days.length) % 7)) % 7;
  const weekdayLabels = Array.from({ length: 7 }, (_, index) =>
    format.weekday(shiftIso(heatmap.date_from, index - offset)),
  );

  return (
    <section className="card flex flex-col">
      <div className="card__head items-center">
        <div>
          <h2 className="card__title">{t('dashboard.activity.title')}</h2>
          <p className="card__sub">{t('dashboard.activity.subtitle')}</p>
        </div>
        <div className="flex items-center gap-1.5 text-2xs text-ink-soft">
          {t('dashboard.activity.less')}
          {INTENSITY_CLASS.map((tone) => (
            <span
              key={tone}
              className={`size-3 rounded-sm border border-line ${tone}`}
              aria-hidden="true"
            />
          ))}
          {t('dashboard.activity.more')}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className="min-w-0">
          <div className="grid grid-cols-7 gap-1 pb-1">
            {weekdayLabels.map((label, index) => (
              <span
                key={`${label}-${index}`}
                className="text-center text-2xs font-semibold text-ink-soft"
              >
                {label}
              </span>
            ))}
          </div>

          <div
            className="grid grid-cols-7 gap-1"
            role="group"
            aria-label={t('dashboard.activity.gridAria')}
          >
            {Array.from({ length: offset }, (_, index) => (
              <span key={`lead-${index}`} aria-hidden="true" />
            ))}
            {heatmap.days.map((day) => {
              const tone = INTENSITY_CLASS[day.intensity] ?? INTENSITY_CLASS[0];
              const isSelected = day.date === selected;
              const label = t('dashboard.activity.dayAria', {
                date: format.date(day.date),
                count: day.event_count,
                out: format.currency(day.outflow),
                in: format.currency(day.inflow),
              });
              return (
                <button
                  key={day.date}
                  type="button"
                  className={`aspect-square w-full cursor-pointer rounded-md border transition-shadow ${tone} ${
                    isSelected
                      ? 'border-accent ring-2 ring-accent/40'
                      : 'border-line hover:ring-2 hover:ring-accent/20'
                  }`}
                  title={label}
                  aria-label={label}
                  aria-pressed={isSelected}
                  onClick={() => setSelected(day.date)}
                />
              );
            })}
            {Array.from({ length: trailing }, (_, index) => (
              <span key={`trail-${index}`} aria-hidden="true" />
            ))}
          </div>

          <p className="card__sub mt-2">
            {t('dashboard.activity.window', {
              from: format.date(heatmap.date_from),
              to: format.date(heatmap.date_to),
            })}
          </p>
        </div>

        <DayDetail date={selected} />
      </div>
    </section>
  );
}
