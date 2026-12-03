import { useCallback } from 'react';
import {
  getAllocation,
  getInvestmentsPreview,
  getInvestmentsSummary,
  getMovers,
  listActivity,
  listHoldings,
} from '../api/investments';
import type {
  AllocationResponse,
  HoldingsResponse,
  InvestmentActivity,
  InvestmentsPreview,
  InvestmentsSummary,
  MoverMode,
  MoversResponse,
  Timeframe,
} from '../api/types';
import { useApi, type Query } from './useApi';

type AssetTypeFilter = 'all' | 'stock' | 'etf' | 'bond' | 'cash';

/** The Dashboard's movers + watchlist mini-card. */
export function useInvestmentsPreview(): Query<InvestmentsPreview> {
  const fetcher = useCallback((signal: AbortSignal) => getInvestmentsPreview(signal), []);
  return useApi(fetcher);
}

/** Portfolio totals, returns and the portfolio vs. S&P 500 curve for a timeframe. */
export function useInvestmentsSummary(timeframe: Timeframe): Query<InvestmentsSummary> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getInvestmentsSummary(timeframe, signal),
    [timeframe],
  );
  return useApi(fetcher);
}

/** Current vs. target weight for each asset class. */
export function useAllocation(): Query<AllocationResponse> {
  const fetcher = useCallback((signal: AbortSignal) => getAllocation(signal), []);
  return useApi(fetcher);
}

/** Every position, optionally filtered by asset type. */
export function useHoldings(assetType: AssetTypeFilter = 'all'): Query<HoldingsResponse> {
  const fetcher = useCallback(
    (signal: AbortSignal) => listHoldings(assetType, signal),
    [assetType],
  );
  return useApi(fetcher);
}

/** The Recent Investment Activity stream, newest first. */
export function useInvestmentActivity(limit = 6): Query<InvestmentActivity[]> {
  const fetcher = useCallback((signal: AbortSignal) => listActivity(limit, signal), [limit]);
  return useApi(fetcher);
}

/** Top movers or the watchlist, with sparklines. */
export function useMovers(mode: MoverMode): Query<MoversResponse> {
  const fetcher = useCallback((signal: AbortSignal) => getMovers(mode, signal), [mode]);
  return useApi(fetcher);
}
