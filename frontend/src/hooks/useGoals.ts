import { useCallback } from 'react';
import { getGoalsPreview, listContributions, listGoals } from '../api/goals';
import type { GoalContribution, GoalsPreview, GoalsResponse } from '../api/types';
import { useApi, type Query } from './useApi';

/** The Dashboard's 3-card goal preview. */
export function useGoalsPreview(): Query<GoalsPreview> {
  const fetcher = useCallback((signal: AbortSignal) => getGoalsPreview(signal), []);
  return useApi(fetcher);
}

/** The Goals page: KPI summary plus every active goal with its pacing math. */
export function useGoals(): Query<GoalsResponse> {
  const fetcher = useCallback((signal: AbortSignal) => listGoals(signal), []);
  return useApi(fetcher);
}

/** Newest-first contribution history for a single goal. */
export function useGoalContributions(goalId: number): Query<GoalContribution[]> {
  const fetcher = useCallback((signal: AbortSignal) => listContributions(goalId, signal), [goalId]);
  return useApi(fetcher);
}
