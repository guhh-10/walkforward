import { useState } from 'react';
import { Pie, PieChart, ResponsiveContainer } from 'recharts';
import type { PeriodSummary } from '../api/types';
import { useI18n } from '../lib/i18n';
import { CATEGORY_COLORS } from '../lib/palette';
import { Icon } from './Icon';

/** Longest amount that fits inside the ring before switching to a compact form. */
const DONUT_MAX_CHARS = 12;

/**
 * "Where Money Went" for the selected range. The backend already trims the
 * split to the top five categories plus a rolled-up Other slice (§4.1).
 */
export function PeriodDonut({ summary }: { summary: PeriodSummary }) {
  const { t, format } = useI18n();
  const [activeKey, setActiveKey] = useState<string | null>(null);

  const slices = summary.by_category.map((slice, index) => ({
    key: String(slice.category_id ?? 'others'),
    label: slice.category_id === null ? t('breakdown.otherCategories') : slice.name,
    total: slice.total,
    pct: slice.pct,
    fill: CATEGORY_COLORS[index % CATEGORY_COLORS.length],
  }));
  const active = slices.find((slice) => slice.key === activeKey) ?? null;

  return (
    <div className="card flex flex-1 flex-col">
      <div className="card__head">
        <div>
          <h2 className="card__title">{t('dashboard.whereWent.title')}</h2>
          <p className="card__sub">{t('dashboard.whereWent.subtitle')}</p>
        </div>
        <Icon name="donut_large" className="text-ink-soft" />
      </div>

      <div
        className="relative my-2 mb-3"
        role="img"
        aria-label={t('dashboard.whereWent.chartAria')}
      >
        {slices.length === 0 ? (
          <div className="mx-auto size-45 rounded-full border-[18px] border-slate-100" />
        ) : (
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie
                data={slices}
                dataKey="total"
                nameKey="label"
                innerRadius="74%"
                outerRadius="100%"
                paddingAngle={slices.length > 1 ? 2 : 0}
                stroke="none"
                onMouseEnter={(_, index) => setActiveKey(slices.at(index)?.key ?? null)}
                onMouseLeave={() => setActiveKey(null)}
              />
            </PieChart>
          </ResponsiveContainer>
        )}
        <div
          className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center"
          aria-hidden="true"
        >
          <span className="max-w-24 truncate text-2xs font-semibold tracking-wide text-slate-400 uppercase">
            {active ? active.label : t('breakdown.total')}
          </span>
          <span className="num mt-0.5 text-sm font-bold whitespace-nowrap text-slate-900">
            {format.currencyFit(active ? active.total : summary.money_out, DONUT_MAX_CHARS)}
          </span>
        </div>
      </div>

      {slices.length === 0 ? (
        <p className="empty-note">{t('dashboard.whereWent.empty')}</p>
      ) : (
        <ul className="grid grid-cols-2 gap-x-4 gap-y-1 border-t border-line-soft pt-3">
          {slices.map((slice) => (
            <li key={slice.key}>
              <button
                type="button"
                className="flex h-7 w-full cursor-pointer items-center justify-between gap-2 rounded-lg border-0 bg-transparent px-2 text-left text-xs transition-colors hover:bg-surface-low"
                aria-label={t('breakdown.sliceAria', {
                  label: slice.label,
                  pct: format.percent(slice.pct, 0),
                  amount: format.currency(slice.total),
                })}
                onMouseEnter={() => setActiveKey(slice.key)}
                onMouseLeave={() => setActiveKey(null)}
                onFocus={() => setActiveKey(slice.key)}
                onBlur={() => setActiveKey(null)}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span
                    className="size-2 shrink-0 rounded-full"
                    style={{ background: slice.fill }}
                  />
                  <span className="truncate">{slice.label}</span>
                </span>
                <span className="num shrink-0 font-medium text-ink-soft">
                  {format.percent(slice.pct, 0)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
