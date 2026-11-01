import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { TransactionOut } from '../src/api/types';
import { ReviewCard } from '../src/components/ReviewCard';
import { renderWithI18n } from './render';

function predicted(
  id: number,
  description: string,
  amount: number,
  confidence: number,
  categoryId: number,
  categoryName: string,
): TransactionOut {
  return {
    id,
    amount,
    type: 'expense',
    date: '2026-10-14',
    description,
    category_id: categoryId,
    category_name: categoryName,
    is_future: false,
    classification: {
      predicted_category_id: categoryId,
      predicted_category: categoryName,
      confidence,
      status: 'PREDICTED',
      model_version: 'v1',
    },
    created_at: '2026-10-14T04:00:00',
    updated_at: '2026-10-14T04:00:00',
  };
}

/** One item per §8.4 tier: high (>=0.8), medium (>=0.5) and needs review (<0.5). */
const QUEUE: TransactionOut[] = [
  predicted(1, 'Taxi ride', 24000, 0.92, 2, 'Transport'),
  predicted(2, 'Whole Foods', 118000, 0.74, 4, 'Groceries'),
  predicted(3, 'Unknown POS #7749', 45000, 0.41, 2, 'Transport'),
];

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function stubApi(items: TransactionOut[]) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
    init?.method === 'PUT'
      ? json(items[0])
      : json({ items, total: items.length, page: 1, page_size: 50 }),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('ReviewCard', () => {
  it('summarises the queue with a per-tier confidence split', async () => {
    stubApi(QUEUE);

    renderWithI18n(<ReviewCard />);

    expect(await screen.findByText('3 transactions to review')).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: 'Confidence: 1 high, 1 medium, 1 needs review' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Approve high confidence (1)' })).toBeEnabled();
  });

  it('renders nothing when the queue is empty', async () => {
    stubApi([]);

    const { container } = renderWithI18n(<ReviewCard />);

    await waitFor(() => expect(container).toBeEmptyDOMElement());
  });

  it('lists the queued transactions once expanded', async () => {
    stubApi(QUEUE);

    renderWithI18n(<ReviewCard />);
    fireEvent.click(await screen.findByRole('button', { name: 'Review all (3)' }));

    expect(screen.getAllByRole('listitem')).toHaveLength(3);
    expect(screen.getByText('Whole Foods')).toBeInTheDocument();
  });

  it('bulk-approves only the high-confidence predictions', async () => {
    const fetchMock = stubApi(QUEUE);

    renderWithI18n(<ReviewCard />);
    fireEvent.click(await screen.findByRole('button', { name: 'Approve high confidence (1)' }));

    await waitFor(() => {
      expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'PUT')).toHaveLength(1);
    });
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
    expect(put?.[0]).toBe('/api/transactions/1');
    expect(JSON.parse(String(put?.[1]?.body))).toMatchObject({
      amount: 24000,
      description: 'Taxi ride',
      category_id: 2,
    });
  });

  it('confirms a single row against its predicted category', async () => {
    const fetchMock = stubApi(QUEUE);

    renderWithI18n(<ReviewCard />);
    fireEvent.click(await screen.findByRole('button', { name: 'Review all (3)' }));

    const rows = screen.getAllByRole('listitem');
    fireEvent.click(within(rows[1]).getByRole('button', { name: 'Confirm' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/transactions/2',
        expect.objectContaining({ method: 'PUT' }),
      );
    });
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
    expect(JSON.parse(String(put?.[1]?.body))).toMatchObject({ category_id: 4 });
  });
});
