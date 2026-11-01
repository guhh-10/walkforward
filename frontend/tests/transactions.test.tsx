import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Category, TransactionOut, TransactionPage } from '../src/api/types';
import { Sidebar } from '../src/components/Sidebar';
import { TransactionDrawer } from '../src/components/TransactionDrawer';
import Transactions from '../src/pages/Transactions';
import { renderWithI18n } from './render';

const CATEGORIES: Category[] = [
  { id: 2, name: 'Dining/Coffee', type: 'expense', is_default: true, created_at: '2026-01-01' },
  { id: 4, name: 'Groceries', type: 'expense', is_default: true, created_at: '2026-01-01' },
  { id: 5, name: 'Salary', type: 'income', is_default: true, created_at: '2026-01-01' },
];

const TXN: TransactionOut = {
  id: 1,
  amount: 85000,
  type: 'expense',
  date: '2026-10-12',
  description: 'Fried rice',
  category_id: 2,
  category_name: 'Dining/Coffee',
  is_future: false,
  classification: {
    predicted_category_id: 2,
    predicted_category: 'Dining/Coffee',
    confidence: 0.42,
    status: 'PREDICTED',
    model_version: 'v1',
  },
  created_at: '2026-10-12T04:00:00',
  updated_at: '2026-10-12T04:00:00',
};

const page = (items: TransactionPage['items']): TransactionPage => ({
  items,
  total: items.length,
  page: 1,
  page_size: 10,
});

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function stubApi(body: TransactionPage) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
    init?.method === 'PUT'
      ? json(body.items[0] ?? null)
      : String(input).includes('/api/categories')
        ? json(CATEGORIES)
        : json(body),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('Transactions', () => {
  it('lists transactions with their category and classification status', async () => {
    stubApi(page([TXN]));

    renderWithI18n(<Transactions />);

    expect(await screen.findByText('Fried rice')).toBeInTheDocument();
    expect(screen.getByText('For review')).toBeInTheDocument();
    expect(screen.getByTitle('Model confidence: Needs review')).toBeInTheDocument();
  });

  it('shows an empty state when there is nothing to list', async () => {
    stubApi(page([]));

    renderWithI18n(<Transactions />);

    expect(await screen.findByText('No transactions')).toBeInTheDocument();
  });

  it('opens the edit drawer for a row', async () => {
    stubApi(page([TXN]));

    renderWithI18n(<Transactions />);
    fireEvent.click(await screen.findByRole('button', { name: 'Edit Fried rice' }));

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('Smart suggestion')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Confirm & learn/ })).toBeInTheDocument();
  });

  it('saves a corrected category through the drawer', async () => {
    const fetchMock = stubApi(page([TXN]));

    renderWithI18n(<Transactions />);
    fireEvent.click(await screen.findByRole('button', { name: 'Edit Fried rice' }));

    // Open the custom dropdown
    const dialog = screen.getByRole('dialog');
    const trigger = within(dialog).getByTestId('select-trigger');
    fireEvent.click(trigger);

    // Select the option
    const option = await screen.findByText('Groceries');
    fireEvent.click(option.closest('button')!);

    fireEvent.click(screen.getByRole('button', { name: 'Save correction' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/transactions/1',
        expect.objectContaining({ method: 'PUT' }),
      );
    });
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
    expect(JSON.parse(String(put?.[1]?.body))).toMatchObject({
      amount: 85000,
      type: 'expense',
      description: 'Fried rice',
      category_id: 4,
    });
  });
});

describe('Add transaction', () => {
  it('creates a transaction from the drawer', async () => {
    const fetchMock = stubApi(page([]));
    const onSaved = vi.fn();

    renderWithI18n(<TransactionDrawer txn={null} onClose={vi.fn()} onSaved={onSaved} />);

    // The Select component defaults to the first option if none is picked.
    // In Add mode, it shows the first option in the trigger.
    expect(await screen.findByText('Dining/Coffee')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Amount'), { target: { value: '25000' } });
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'Milk coffee' } });
    fireEvent.click(screen.getByRole('button', { name: /Add transaction/ }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/transactions',
        expect.objectContaining({ method: 'POST' }),
      );
    });
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
      amount: 25000,
      type: 'expense',
      description: 'Milk coffee',
      category_id: 2,
    });
    expect(onSaved).toHaveBeenCalledOnce();
  });

  it('exposes the action from the sidebar', () => {
    const onAdd = vi.fn();

    renderWithI18n(<Sidebar active="transactions" onAddTransaction={onAdd} />);
    fireEvent.click(screen.getByRole('button', { name: 'Add transaction' }));

    expect(onAdd).toHaveBeenCalledOnce();
  });
});
