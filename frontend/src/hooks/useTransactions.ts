import { useCallback } from 'react';
import { getTransactions } from '../api/transactions';
import type { SortBy, SortDir, StatusFilter, TransactionPage, TransactionType } from '../api/types';
import { useApi, type Query } from './useApi';

export function useRecentTransactions(limit: number): Query<TransactionPage> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getTransactions({ page: 1, page_size: limit }, signal),
    [limit],
  );
  return useApi(fetcher);
}

export interface TransactionListFilters {
  q?: string;
  type?: TransactionType;
  status?: StatusFilter;
  /** Shortcut for `status=PREDICTED` used by the Needs Category tab. */
  needsCategory?: boolean;
  categoryId?: number;
  accountIds?: number[];
  from?: string;
  to?: string;
  sortBy?: SortBy;
  sortDir?: SortDir;
  page: number;
  pageSize: number;
}

/** The browsable transaction list, narrowed by search, category, type, status, account and date. */
export function useTransactionList(filters: TransactionListFilters): Query<TransactionPage> {
  const { q, type, status, needsCategory, categoryId, from, to, sortBy, sortDir, page, pageSize } =
    filters;
  // Arrays can't be dependency values directly; the joined key stands in for them.
  const accountKey = filters.accountIds?.join(',') ?? '';

  const fetcher = useCallback(
    (signal: AbortSignal) => {
      const accountIds = accountKey === '' ? undefined : accountKey.split(',').map(Number);
      return getTransactions(
        {
          q,
          type,
          status,
          needs_category: needsCategory,
          category_id: categoryId,
          account_ids: accountIds,
          from,
          to,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: pageSize,
        },
        signal,
      );
    },
    [
      q,
      type,
      status,
      needsCategory,
      categoryId,
      accountKey,
      from,
      to,
      sortBy,
      sortDir,
      page,
      pageSize,
    ],
  );
  return useApi(fetcher);
}

/** Number of transactions whose predicted category still awaits confirmation. */
export function useReviewCount(): Query<number> {
  const fetcher = useCallback(
    async (signal: AbortSignal) =>
      (await getTransactions({ status: 'PREDICTED', page_size: 1 }, signal)).total,
    [],
  );
  return useApi(fetcher);
}

/** The review queue: transactions whose predicted category awaits confirmation. */
export function useReviewQueue(page: number, pageSize: number): Query<TransactionPage> {
  const fetcher = useCallback(
    (signal: AbortSignal) =>
      getTransactions({ status: 'PREDICTED', page, page_size: pageSize }, signal),
    [page, pageSize],
  );
  return useApi(fetcher);
}
