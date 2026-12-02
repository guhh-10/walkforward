import { request } from './client';
import type { Account, AccountInput } from './types';

export function getAccounts(
  { includeInactive = true }: { includeInactive?: boolean } = {},
  signal?: AbortSignal,
): Promise<Account[]> {
  return request('/accounts', { params: { include_inactive: includeInactive }, signal });
}

export function createAccount(body: AccountInput, signal?: AbortSignal): Promise<Account> {
  return request('/accounts', { method: 'POST', body, signal });
}

export function updateAccount(
  id: number,
  body: Partial<AccountInput>,
  signal?: AbortSignal,
): Promise<Account> {
  return request(`/accounts/${id}`, { method: 'PATCH', body, signal });
}

export function deleteAccount(id: number, signal?: AbortSignal): Promise<void> {
  return request(`/accounts/${id}`, { method: 'DELETE', signal });
}
