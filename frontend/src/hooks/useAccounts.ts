import { useCallback } from 'react';
import { getAccounts } from '../api/accounts';
import type { Account } from '../api/types';
import { useApi, type Query } from './useApi';

/** All accounts (including inactive) for filter ribbons and Settings. */
export function useAccounts(): Query<Account[]> {
  const fetcher = useCallback((signal: AbortSignal) => getAccounts({}, signal), []);
  return useApi(fetcher);
}
