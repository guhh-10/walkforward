import { request, requestText } from './client';
import type {
  AllocationResponse,
  AllocationTargetInput,
  Holding,
  HoldingInput,
  HoldingsResponse,
  InvestmentActivity,
  InvestmentActivityInput,
  InvestmentsPreview,
  InvestmentsSummary,
  MoverMode,
  MoversResponse,
  SyncResult,
  Timeframe,
} from './types';

type AssetTypeFilter = 'all' | 'stock' | 'etf' | 'bond' | 'cash';

/** Read-only movers + watchlist preview for the Dashboard mini-card. */
export function getInvestmentsPreview(signal?: AbortSignal): Promise<InvestmentsPreview> {
  return request('/investments/preview', { signal });
}

/** Portfolio totals, returns and the portfolio vs. S&P 500 curve. */
export function getInvestmentsSummary(
  timeframe: Timeframe,
  signal?: AbortSignal,
): Promise<InvestmentsSummary> {
  return request('/investments/summary', { params: { timeframe }, signal });
}

/** Current vs. target weight for each asset class. */
export function getAllocation(signal?: AbortSignal): Promise<AllocationResponse> {
  return request('/investments/allocation', { signal });
}

/** Persists the target weights and returns the refreshed allocation. */
export function setAllocationTargets(
  targets: AllocationTargetInput[],
  signal?: AbortSignal,
): Promise<AllocationResponse> {
  return request('/investments/allocation/targets', {
    method: 'PUT',
    body: { targets },
    signal,
  });
}

/** Every position, optionally filtered by asset type. */
export function listHoldings(
  assetType: AssetTypeFilter,
  signal?: AbortSignal,
): Promise<HoldingsResponse> {
  return request('/investments/holdings', { params: { asset_type: assetType }, signal });
}

export function createHolding(body: HoldingInput, signal?: AbortSignal): Promise<Holding> {
  return request('/investments/holdings', { method: 'POST', body, signal });
}

export function updateHolding(
  id: number,
  body: Partial<HoldingInput>,
  signal?: AbortSignal,
): Promise<Holding> {
  return request(`/investments/holdings/${id}`, { method: 'PUT', body, signal });
}

export function deleteHolding(id: number): Promise<void> {
  return request(`/investments/holdings/${id}`, { method: 'DELETE' });
}

/** The Recent Investment Activity stream, newest first. */
export function listActivity(limit: number, signal?: AbortSignal): Promise<InvestmentActivity[]> {
  return request('/investments/activity', { params: { limit }, signal });
}

/** Logs a trade and folds it into the position's shares / weighted cost basis. */
export function logActivity(
  body: InvestmentActivityInput,
  signal?: AbortSignal,
): Promise<InvestmentActivity> {
  return request('/investments/activity', { method: 'POST', body, signal });
}

/** Top movers (by absolute day change) or the watchlist, with sparklines. */
export function getMovers(mode: MoverMode, signal?: AbortSignal): Promise<MoversResponse> {
  return request('/investments/movers', { params: { mode }, signal });
}

/** Refreshes live quotes + benchmark; TTL-debounced unless forced. */
export function syncInvestments(force = false, signal?: AbortSignal): Promise<SyncResult> {
  return request('/investments/sync', { method: 'POST', params: { force }, signal });
}

/** CSV of every position, most valuable first. */
export function exportInvestmentsCsv(): Promise<string> {
  return requestText('/investments/export');
}
