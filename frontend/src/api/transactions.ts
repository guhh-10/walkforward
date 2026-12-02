import { request, requestText } from './client';
import type {
  BulkAction,
  BulkResult,
  TransactionInput,
  TransactionOut,
  TransactionPage,
  TransactionQuery,
} from './types';

export function getTransactions(
  query: TransactionQuery = {},
  signal?: AbortSignal,
): Promise<TransactionPage> {
  return request('/transactions', { params: { ...query }, signal });
}

/** Creates a transaction; the backend derives the classification status. */
export function createTransaction(
  body: TransactionInput,
  signal?: AbortSignal,
): Promise<TransactionOut> {
  return request('/transactions', { method: 'POST', body, signal });
}

/** Replaces a transaction; the backend derives the classification status. */
export function updateTransaction(
  id: number,
  body: TransactionInput,
  signal?: AbortSignal,
): Promise<TransactionOut> {
  return request(`/transactions/${id}`, { method: 'PUT', body, signal });
}

/** Inline category change from the table pill; updates the classification state. */
export function patchTransactionCategory(
  id: number,
  categoryId: number,
  signal?: AbortSignal,
): Promise<TransactionOut> {
  return request(`/transactions/${id}/category`, {
    method: 'PATCH',
    body: { category_id: categoryId },
    signal,
  });
}

/** Batch categorize / confirm / delete selected rows. */
export function bulkTransactions(body: BulkAction, signal?: AbortSignal): Promise<BulkResult> {
  return request('/transactions/bulk', { method: 'POST', body, signal });
}

/** RFC-4180 CSV of the rows matching the active filters. */
export function exportTransactions(
  query: TransactionQuery = {},
  signal?: AbortSignal,
): Promise<string> {
  return requestText('/transactions/export', { params: { ...query }, signal });
}
