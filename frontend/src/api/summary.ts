import { request } from './client';
import type { CashflowSeries, MonthlySummary, TrendPoint } from './types';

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
