import { useCallback } from 'react';
import { getGoalsPreview } from '../api/goals';
import type { GoalsPreview } from '../api/types';
import { useApi, type Query } from './useApi';

/** The Dashboard's 3-card goal preview. */
export function useGoalsPreview(): Query<GoalsPreview> {
  const fetcher = useCallback((signal: AbortSignal) => getGoalsPreview(signal), []);
  return useApi(fetcher);
}
