import { request } from './client';
import type {
  AllocationItem,
  AllocationsInput,
  AllocationsResult,
  Goal,
  GoalContribution,
  GoalContributionInput,
  GoalInput,
  GoalsPreview,
  GoalsResponse,
  RebalanceResult,
} from './types';

/** Read-only goal preview for the Dashboard's 3-card section. */
export function getGoalsPreview(signal?: AbortSignal): Promise<GoalsPreview> {
  return request('/goals/preview', { signal });
}

/** The Goals page: KPI summary plus every active goal with its pacing math. */
export function listGoals(signal?: AbortSignal): Promise<GoalsResponse> {
  return request('/goals', { signal });
}

export function createGoal(body: GoalInput, signal?: AbortSignal): Promise<Goal> {
  return request('/goals', { method: 'POST', body, signal });
}

export function updateGoal(id: number, body: GoalInput, signal?: AbortSignal): Promise<Goal> {
  return request(`/goals/${id}`, { method: 'PUT', body, signal });
}

export function deleteGoal(id: number): Promise<void> {
  return request(`/goals/${id}`, { method: 'DELETE' });
}

/** Records a deposit and folds it into the goal's current balance. */
export function addContribution(
  id: number,
  body: GoalContributionInput,
): Promise<GoalContribution> {
  return request(`/goals/${id}/contributions`, { method: 'POST', body });
}

/** Newest-first contribution history for one goal. */
export function listContributions(id: number, signal?: AbortSignal): Promise<GoalContribution[]> {
  return request(`/goals/${id}/contributions`, { signal });
}

/** Atomically persists every slider value; returns the unallocated cushion. */
export function setAllocations(
  allocations: AllocationItem[],
  signal?: AbortSignal,
): Promise<AllocationsResult> {
  const body: AllocationsInput = { allocations };
  return request('/goals/allocations', { method: 'PUT', body, signal });
}

/** Auto-Rebalance Solver: move surplus pacing onto behind-schedule goals. */
export function rebalanceGoals(signal?: AbortSignal): Promise<RebalanceResult> {
  return request('/goals/rebalance', { method: 'POST', signal });
}
