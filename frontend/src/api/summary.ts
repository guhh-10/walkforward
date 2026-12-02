import { request } from './client';
import type {
  ActivityHeatmap,
  CashflowSeries,
  MonthlySummary,
  PeriodSummary,
  TrendPoint,
} from './types';

/** Income, expense, net, and per-category split for a month (defaults to the current one). */
export function getMonthlySummary(month?: string, signal?: AbortSignal): Promise<MonthlySummary> {
  return request('/summary/monthly', { params: { month }, signal });
}

/** Income/expense/net for the last N calendar months, oldest first. */
export function getTrends(months = 12, signal?: AbortSignal): Promise<TrendPoint[]> {
  return request('/summary/trends', { params: { months }, signal });
}

export function getCashflow(
  {
    range = '30D',
    bucket = 'day',
    from,
    to,
  }: { range?: string; bucket?: 'day' | 'week'; from?: string; to?: string } = {},
  signal?: AbortSignal,
): Promise<CashflowSeries> {
  return request('/summary/cashflow', { params: { range, bucket, from, to }, signal });
}

/** Range KPIs (money in/out, left over, savings rate) with prior-period deltas. */
export function getPeriodSummary(
  { range = '30D', from, to }: { range?: string; from?: string; to?: string } = {},
  signal?: AbortSignal,
): Promise<PeriodSummary> {
  return request('/summary/period', { params: { range, from, to }, signal });
}

/** Per-day inflow/outflow/event counts and 0..4 intensity for the heatmap grid. */
export function getActivityHeatmap(
  { from, to }: { from?: string; to?: string } = {},
  signal?: AbortSignal,
): Promise<ActivityHeatmap> {
  return request('/summary/activity-heatmap', { params: { from, to }, signal });
}
