import type { ModelMetrics } from '../api/types';
import { useI18n } from '../lib/i18n';

interface BacktestTableProps {
  perModel: Record<string, ModelMetrics>;
  selected: string;
  errorsUsed: number;
}

export function BacktestTable({ perModel, selected, errorsUsed }: BacktestTableProps) {
  const { t, format } = useI18n();
  const rows = Object.entries(perModel).sort(([, a], [, b]) => a.mae - b.mae);
  /** Falls back to the raw model id when no translation is registered. */
  const modelName = (name: string) => {
    const key = `backtest.names.${name}`;
    const label = t(key);
    return label === key ? name : label;
  };

  return (
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-sm">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-primary">
            {t('backtest.title')}
          </h2>
          <p className="text-sm text-ink-soft">{t('backtest.subtitle', { count: errorsUsed })}</p>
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
                {t('backtest.model')}
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                MAE
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                RMSE
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                MAPE
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                {t('backtest.mase')}
              </th>
              <th
                scope="col"
                className="border-t-0 px-3 py-2 text-right text-xs font-semibold text-ink-soft tabular-nums"
              >
                {t('backtest.wape')}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, m]) => (
              <tr key={name}>
                <th
                  scope="row"
                  className="border-t border-slate-100 px-3 py-2 text-left font-semibold text-primary"
                >
                  {modelName(name)}
                  {name === selected && (
                    <span className="pill pill--positive ml-2">{t('backtest.selected')}</span>
                  )}
                </th>
                <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                  {format.currency(m.mae)}
                </td>
                <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                  {format.currency(m.rmse)}
                </td>
                <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                  {m.mape === null ? '–' : format.percent(m.mape)}
                  {m.mape_excluded > 0 && (
                    <span className="text-2xs text-ink-soft">
                      {' '}
                      {t('backtest.zeroMonthsSkipped', { count: m.mape_excluded })}
                    </span>
                  )}
                </td>
                <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                  {m.mase === null ? '–' : m.mase.toFixed(2)}
                </td>
                <td className="border-t border-slate-100 px-3 py-2 text-right tabular-nums">
                  {format.percent(m.wape)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
