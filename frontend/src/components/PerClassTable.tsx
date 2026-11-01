import type { ClassMetrics } from '../api/types';
import { useI18n } from '../lib/i18n';

const LOW_RECALL = 0.3;
const LOW_RECALL_MIN_SUPPORT = 5;

export function PerClassTable({ classes }: { classes: ClassMetrics[] }) {
  const { t, format } = useI18n();
  const percent = (value: number | null): string =>
    value === null ? '–' : format.percent(value * 100);

  return (
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-sm">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-primary">
            {t('perClass.title')}
          </h2>
          <p className="text-sm text-ink-soft">{t('perClass.subtitle')}</p>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-left text-xs font-semibold text-ink-soft"
              >
                {t('perClass.category')}
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                {t('perClass.precision')}
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                {t('perClass.recall')}
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                {t('perClass.f1')}
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                {t('perClass.support')}
              </th>
            </tr>
          </thead>
          <tbody>
            {classes.map((c) => {
              const lowRecall =
                c.recall !== null && c.recall < LOW_RECALL && c.support >= LOW_RECALL_MIN_SUPPORT;
              return (
                <tr key={c.category_id} className={c.support === 0 ? 'text-ink-soft' : undefined}>
                  <th
                    scope="row"
                    className="border-t border-slate-100 px-3 py-2 text-left font-semibold text-primary"
                  >
                    {c.name}
                  </th>
                  <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                    {percent(c.precision)}
                  </td>
                  <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                    {lowRecall ? (
                      <span className="pill pill--warning">{percent(c.recall)}</span>
                    ) : (
                      percent(c.recall)
                    )}
                  </td>
                  <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                    {percent(c.f1)}
                  </td>
                  <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                    {c.support}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
