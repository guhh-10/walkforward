import { useCallback } from 'react';
import { getTransactions } from '../api/transactions';
import type { ClassificationStatus, TransactionPage, TransactionType } from '../api/types';
import { useApi, type Query } from './useApi';

export function useRecentTransactions(limit: number): Query<TransactionPage> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getTransactions({ page: 1, page_size: limit }, signal),
    [limit],
  );
  return useApi(fetcher);
}

/** The browsable transaction list, narrowed by search text, category, type and status. */
export function useTransactionList({
  q,
  type,
  status,
  categoryId,
  page,
  pageSize,
}: {
  q?: string;
  type?: TransactionType;
  status?: ClassificationStatus;
  categoryId?: number;
  page: number;
  pageSize: number;
}): Query<TransactionPage> {
  const fetcher = useCallback(
    (signal: AbortSignal) =>
      getTransactions(
        { q, type, status, category_id: categoryId, page, page_size: pageSize },
        signal,
      ),
    [q, type, status, categoryId, page, pageSize],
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
