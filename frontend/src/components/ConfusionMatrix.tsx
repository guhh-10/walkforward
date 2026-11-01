import type { ConfusionMatrix as ConfusionMatrixData } from '../api/types';
import { useT } from '../lib/i18n';

export function ConfusionMatrix({ data }: { data: ConfusionMatrixData }) {
  const t = useT();
  return (
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-sm">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-primary">
            {t('confusion.title')}
          </h2>
          <p className="text-sm text-ink-soft">{t('confusion.subtitle')}</p>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="border-separate border-spacing-0.5 text-xs">
          <caption className="sr-only">{t('confusion.caption')}</caption>
          <thead>
            <tr>
              <th
                scope="col"
                className="px-2 py-1 text-left text-2xs whitespace-nowrap text-ink-soft"
              >
                {t('confusion.corner')}
              </th>
              {data.labels.map((label) => (
                <th
                  key={label}
                  scope="col"
                  className="max-w-22 truncate px-1.5 py-1 text-center font-semibold text-ink-muted"
                  title={label}
                >
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.matrix.map((row, i) => {
              const rowMax = Math.max(...row, 1);
              return (
                <tr key={data.labels[i]}>
                  <th
                    scope="row"
                    className="max-w-36 truncate px-2 py-1 text-left font-semibold text-ink-muted"
                    title={data.labels[i]}
                  >
                    {data.labels[i]}
                  </th>
                  {row.map((count, j) => (
                    <td
                      key={data.labels[j]}
                      className={`h-8 min-w-10 rounded-md bg-slate-50 text-center tabular-nums ${
                        i === j ? 'font-bold' : ''
                      }`}
                      style={
                        count > 0
                          ? { background: `rgba(0, 81, 213, ${0.1 + (0.6 * count) / rowMax})` }
                          : undefined
                      }
                    >
                      {count === 0 ? '' : count}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
