import { fireEvent, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { TransactionPage } from '../src/api/types';
import { TopbarActions } from '../src/components/TopbarActions';
import { renderWithI18n } from './render';

function stubReviewCount(total: number) {
  const fetchMock = vi.fn(() =>
    Promise.resolve(
      new Response(
        JSON.stringify({ items: [], total, page: 1, page_size: 1 } satisfies TransactionPage),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    ),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('TopbarActions', () => {
  it('hands the trimmed search term to the caller', () => {
    stubReviewCount(0);
    const onSearch = vi.fn();

    renderWithI18n(<TopbarActions onSearch={onSearch} onOpenFilters={vi.fn()} />);
    fireEvent.change(screen.getByLabelText('Search transactions'), {
      target: { value: '  coffee  ' },
    });
    fireEvent.submit(screen.getByRole('search'));

    expect(onSearch).toHaveBeenCalledWith('coffee');
  });

  it('runs the filter shortcut', () => {
    stubReviewCount(0);
    const onOpenFilters = vi.fn();

    renderWithI18n(<TopbarActions onSearch={vi.fn()} onOpenFilters={onOpenFilters} />);
    fireEvent.click(screen.getByRole('button', { name: 'Adjust filters' }));

    expect(onOpenFilters).toHaveBeenCalledOnce();
  });

  it('links the bell to the review queue and flags the pending count', async () => {
    stubReviewCount(3);

    renderWithI18n(<TopbarActions onSearch={vi.fn()} onOpenFilters={vi.fn()} />);

    const bell = await screen.findByRole('link', { name: '3 transactions to review' });
    expect(bell).toHaveAttribute('href', '#review');
  });
});
