import { request } from './client';
import type { InvestmentsPreview } from './types';

/** Read-only movers + watchlist preview for the Dashboard mini-card. */
export function getInvestmentsPreview(signal?: AbortSignal): Promise<InvestmentsPreview> {
  return request('/investments/preview', { signal });
}
