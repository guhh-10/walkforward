import { useCallback } from 'react';
import { getActivityHeatmap, getMonthlySummary, getPeriodSummary, getTrends } from '../api/summary';
import type { ActivityHeatmap, MonthlySummary, PeriodSummary, TrendPoint } from '../api/types';
import { useApi, type Query } from './useApi';

export function useMonthlySummary(month: string): Query<MonthlySummary> {
  const fetcher = useCallback((signal: AbortSignal) => getMonthlySummary(month, signal), [month]);
  return useApi(fetcher);
}

export function useTrends(months: number): Query<TrendPoint[]> {
  const fetcher = useCallback((signal: AbortSignal) => getTrends(months, signal), [months]);
  return useApi(fetcher);
}

/** Range-based Dashboard KPIs with the prior-period comparison. */
export function usePeriodSummary(range: string): Query<PeriodSummary> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getPeriodSummary({ range }, signal),
    [range],
  );
  return useApi(fetcher);
}

/** The Daily Activity heatmap grid for a date range (defaults to 90 days). */
export function useActivityHeatmap(from?: string, to?: string): Query<ActivityHeatmap> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getActivityHeatmap({ from, to }, signal),
    [from, to],
  );
  return useApi(fetcher);
}
