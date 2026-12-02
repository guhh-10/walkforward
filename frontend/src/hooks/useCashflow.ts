import { useCallback } from 'react';
import { getCashflow } from '../api/summary';
import type { CashflowSeries } from '../api/types';
import { useApi, type Query } from './useApi';

/** Daily or weekly money-in/out/net series for the Transactions flow charts. */
export function useCashflow(
  range: string,
  bucket: 'day' | 'week',
  from?: string,
  to?: string,
): Query<CashflowSeries> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getCashflow({ range, bucket, from, to }, signal),
    [range, bucket, from, to],
  );
  return useApi(fetcher);
}
