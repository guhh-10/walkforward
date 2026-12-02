import { useMemo, useSyncExternalStore } from 'react';

/** Primary nav pages, the developer-only ML pages, and Settings. */
export type PageId =
  | 'dashboard'
  | 'transactions'
  | 'investments'
  | 'goals'
  | 'forecasting'
  | 'review'
  | 'model'
  | 'settings';

function subscribe(onChange: () => void): () => void {
  window.addEventListener('hashchange', onChange);
  return () => window.removeEventListener('hashchange', onChange);
}

function currentHash(): string {
  return window.location.hash;
}

function serverHash(): string {
  return '';
}

/** `#overview` and `#forecast` stay as aliases so bookmarks and tests keep working. */
const PAGES: Record<string, PageId> = {
  '#dashboard': 'dashboard',
  '#overview': 'dashboard',
  '#transactions': 'transactions',
  '#investments': 'investments',
  '#goals': 'goals',
  '#forecasting': 'forecasting',
  '#forecast': 'forecasting',
  '#review': 'review',
  '#model': 'model',
  '#settings': 'settings',
};

export interface Route {
  page: PageId;
  /** The query string after the page, e.g. '#transactions?q=coffee'. */
  params: URLSearchParams;
}

/** The current page and its hash parameters ('#model', '#transactions?q=coffee'). */
export function useHashRoute(): Route {
  const hash = useSyncExternalStore(subscribe, currentHash, serverHash);
  return useMemo(() => {
    const [path, query = ''] = hash.replace(/^#/, '').split('?');
    return { page: PAGES[`#${path}`] ?? 'dashboard', params: new URLSearchParams(query) };
  }, [hash]);
}
