import { request } from './client';
import type { GoalsPreview } from './types';

/** Read-only goal preview for the Dashboard's 3-card section. */
export function getGoalsPreview(signal?: AbortSignal): Promise<GoalsPreview> {
  return request('/goals/preview', { signal });
}
