import { useMemo, useSyncExternalStore } from 'react';

export type PageId = 'overview' | 'transactions' | 'review' | 'forecast' | 'model' | 'settings';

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

const PAGES: Record<string, PageId> = {
  '#transactions': 'transactions',
  '#review': 'review',
  '#forecast': 'forecast',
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
    return { page: PAGES[`#${path}`] ?? 'overview', params: new URLSearchParams(query) };
  }, [hash]);
}
