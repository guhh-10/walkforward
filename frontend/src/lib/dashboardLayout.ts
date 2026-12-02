import type { Workspace } from '../api/types';

/**
 * The Dashboard sections the Customize drawer can reorder and hide. The order
 * here is the default order, and the ids are persisted verbatim inside the
 * workspace row's `dashboard_layout` JSON (§4.6).
 */
export const DASHBOARD_SECTIONS = [
  'kpis',
  'flow',
  'goals',
  'activity',
  'investments',
  'transactions',
] as const;

export type DashboardSection = (typeof DASHBOARD_SECTIONS)[number];

export interface DashboardLayout {
  order: DashboardSection[];
  hidden: DashboardSection[];
}

export const DEFAULT_LAYOUT: DashboardLayout = {
  order: [...DASHBOARD_SECTIONS],
  hidden: [],
};

function isSection(value: unknown): value is DashboardSection {
  return typeof value === 'string' && (DASHBOARD_SECTIONS as readonly string[]).includes(value);
}

function toSectionList(value: unknown): DashboardSection[] {
  return Array.isArray(value) ? value.filter(isSection) : [];
}

/**
 * Reads the stored `dashboard_layout`. Sections added by a later release are
 * appended, and ids that are no longer part of the Dashboard are dropped, so an
 * older saved layout never hides a section.
 */
export function resolveLayout(stored: Workspace['dashboard_layout']): DashboardLayout {
  if (!stored) return DEFAULT_LAYOUT;

  const order = toSectionList(stored.order);
  const hidden = toSectionList(stored.hidden);
  const missing = DASHBOARD_SECTIONS.filter((id) => !order.includes(id));
  return { order: [...order, ...missing], hidden };
}

/** The JSON shape written back through `PATCH /api/workspace`. */
export function toStoredLayout(layout: DashboardLayout): Record<string, unknown> {
  return { order: layout.order, hidden: layout.hidden };
}
