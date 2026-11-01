import type { CategoryBreakdownItem, TrendPoint } from '../api/types';

export const HORIZONS = [6, 12] as const;
export type Horizon = (typeof HORIZONS)[number];

export interface Delta {
  diff: number;
  /** Relative change in percent; null when the previous value was zero. */
  pct: number | null;
}

export function computeDelta(current: number, previous: number): Delta {
  const diff = current - previous;
  return { diff, pct: previous === 0 ? null : (diff / previous) * 100 };
}

/** Net as a share of income, or null when there was no income. */
export function savingsRate(income: number, net: number): number | null {
  return income > 0 ? (net / income) * 100 : null;
}

export interface Slice {
  key: string;
  label: string;
  total: number;
  pct: number;
}

/** Keeps the n largest categories and folds the rest into one "Other categories" slice. */
export function groupTopN(items: CategoryBreakdownItem[], n: number): Slice[] {
  const sorted = [...items].sort((a, b) => b.total - a.total);
  const toSlice = (item: CategoryBreakdownItem): Slice => ({
    key: String(item.category_id),
    label: item.name,
    total: item.total,
    pct: item.pct,
  });
  if (sorted.length <= n + 1) return sorted.map(toSlice);

  const rest = sorted.slice(n);
  return [
    ...sorted.slice(0, n).map(toSlice),
    {
      key: 'others',
      label: 'Other categories',
      total: rest.reduce((sum, item) => sum + item.total, 0),
      pct: Math.round(rest.reduce((sum, item) => sum + item.pct, 0) * 100) / 100,
    },
  ];
}

export interface ChartRow extends TrendPoint {
  /** True for the calendar month that is still in progress. */
  partial: boolean;
  incomeSolid: number | null;
  incomeDash: number | null;
  expenseSolid: number | null;
  expenseDash: number | null;
}

/**
 * Splits each series into a solid part (finished months) and a dashed part that
 * bridges the last finished month to the month in progress, so a part-way month
 * does not read as a collapse.
 */
export function toChartRows(points: TrendPoint[], now: string): ChartRow[] {
  const partialIndex = points.findIndex((p) => p.month === now);
  return points.map((p, i) => {
    const partial = i === partialIndex;
    const dashed = partial || (partialIndex !== -1 && i === partialIndex - 1);
    return {
      ...p,
      partial,
      incomeSolid: partial ? null : p.income,
      incomeDash: dashed ? p.income : null,
      expenseSolid: partial ? null : p.expense,
      expenseDash: dashed ? p.expense : null,
    };
  });
}
