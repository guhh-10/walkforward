import { useCallback } from 'react';
import { getInvestmentsPreview } from '../api/investments';
import type { InvestmentsPreview } from '../api/types';
import { useApi, type Query } from './useApi';

/** The Dashboard's movers + watchlist mini-card. */
export function useInvestmentsPreview(): Query<InvestmentsPreview> {
  const fetcher = useCallback((signal: AbortSignal) => getInvestmentsPreview(signal), []);
  return useApi(fetcher);
}
