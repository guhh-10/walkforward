import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Async } from '../src/components/Async';
import type { Query } from '../src/hooks/useApi';
import { renderWithI18n } from './render';

function query<T>(overrides: Partial<Query<T>>): Query<T> {
  return { data: null, error: null, loading: false, reload: () => {}, ...overrides };
}

describe('Async', () => {
  it('announces loading with a skeleton placeholder', () => {
    renderWithI18n(<Async query={query<string>({ loading: true })}>{() => null}</Async>);
    const skeleton = screen.getByRole('status');
    expect(skeleton).toHaveClass('skeleton');
    expect(skeleton).toHaveTextContent('Loading…');
  });

  it('shows the error and retries on demand', () => {
    const reload = vi.fn();
    renderWithI18n(
      <Async query={query<string>({ error: new Error('Request failed'), reload })}>
        {() => null}
      </Async>,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Request failed');
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(reload).toHaveBeenCalledOnce();
  });

  it('renders the data once it has settled', () => {
    renderWithI18n(
      <Async query={query<string>({ data: 'ready' })}>{(value) => <p>{value}</p>}</Async>,
    );
    expect(screen.getByText('ready')).toBeInTheDocument();
  });
});
