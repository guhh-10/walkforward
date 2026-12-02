import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type {
  ActivityHeatmap,
  Category,
  CashflowSeries,
  GoalsPreview,
  InvestmentsPreview,
  PeriodSummary,
  TransactionOut,
  TransactionPage,
  Workspace,
} from '../src/api/types';
import { I18nProvider } from '../src/lib/i18n';
import { WorkspaceProvider } from '../src/lib/workspace';
import Dashboard from '../src/pages/Dashboard';

const PERIOD: PeriodSummary = {
  range: '30D',
  date_from: '2026-11-02',
  date_to: '2026-12-01',
  money_in: 5000,
  money_out: 3200,
  left_over: 1800,
  savings_rate_pct: 36,
  threshold: 3000,
  prev_period_deltas: {
    money_in: { diff: 500, pct: 11.1 },
    money_out: { diff: -200, pct: -5.9 },
    left_over: { diff: 700, pct: 63.6 },
  },
  // Empty on purpose: the donut then draws its placeholder ring instead of a
  // Recharts pie, which keeps the test free of a ResizeObserver polyfill.
  by_category: [],
};

const CASHFLOW: CashflowSeries = {
  bucket: 'day',
  date_from: '2026-11-02',
  date_to: '2026-12-01',
  total_in: 5000,
  total_out: 3200,
  total_net: 1800,
  points: [],
};

const HEATMAP: ActivityHeatmap = {
  date_from: '2026-09-01',
  date_to: '2026-12-01',
  max_outflow: 85000,
  days: [
    { date: '2026-09-01', inflow: 0, outflow: 85000, event_count: 2, intensity: 4 },
    { date: '2026-09-02', inflow: 500000, outflow: 0, event_count: 1, intensity: 1 },
  ],
};

const GOALS: GoalsPreview = {
  items: [
    {
      id: 1,
      name: 'Emergency Fund',
      icon: 'savings',
      horizon_type: 'short',
      current: 4000,
      target: 10000,
      pct: 40,
      monthly_allocation: 250,
      target_date: '2027-06-01',
    },
  ],
  total_count: 1,
  funded_pct: 40,
};

const INVESTMENTS: InvestmentsPreview = {
  total_portfolio_value: 25000,
  movers: [
    {
      ticker: 'AAPL',
      name: 'Apple Inc.',
      asset_type: 'stock',
      price: 232.5,
      change_pct: 1.8,
      sparkline: [228, 229.5, 230, 232.5],
    },
  ],
  watchlist: [],
};

const CATEGORIES: Category[] = [
  { id: 2, name: 'Dining/Coffee', type: 'expense', is_default: true, created_at: '2026-01-01' },
];

const TXN: TransactionOut = {
  id: 1,
  amount: 85000,
  type: 'expense',
  date: '2026-10-12',
  txn_time: null,
  description: 'Fried rice',
  note: null,
  fee: 0,
  settlement_status: 'CLEARED',
  category_id: 2,
  category_name: 'Dining/Coffee',
  account_id: 1,
  account_name: 'Everyday Checking',
  account_mask: '1234',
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

const TRANSACTIONS: TransactionPage = {
  items: [TXN],
  total: 1,
  page: 1,
  page_size: 6,
};

const EMPTY_PAGE: TransactionPage = { items: [], total: 0, page: 1, page_size: 8 };

const WORKSPACE: Workspace = {
  user_name: 'Jane Doe',
  user_email: 'jane@example.com',
  currency: 'USD',
  locale: 'en',
  monthly_threshold: 2000,
  monthly_surplus: 500,
  dashboard_layout: null,
};

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function stubApi() {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/api/workspace')) {
      if (init?.method === 'PATCH') {
        return json({ ...WORKSPACE, ...JSON.parse(String(init.body)) });
      }
      return json(WORKSPACE);
    }
    if (url.includes('/api/summary/period')) return json(PERIOD);
    if (url.includes('/api/summary/cashflow')) return json(CASHFLOW);
    if (url.includes('/api/summary/activity-heatmap')) return json(HEATMAP);
    if (url.includes('/api/goals/preview')) return json(GOALS);
    if (url.includes('/api/investments/preview')) return json(INVESTMENTS);
    if (url.includes('/api/categories')) return json(CATEGORIES);
    // The heatmap's day drilldown narrows by date; the preview table does not.
    if (url.includes('from=')) return json(EMPTY_PAGE);
    return json(TRANSACTIONS);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('Dashboard', () => {
  it('renders all six live-backed sections', async () => {
    stubApi();

    render(<Dashboard />, {
      wrapper: ({ children }) => <I18nProvider>{children}</I18nProvider>,
    });

    // 2. KPI strip
    const kpis = await screen.findByLabelText('Period key metrics');
    expect(within(kpis).getByText('Money In')).toBeInTheDocument();
    expect(within(kpis).getByText('Money Out')).toBeInTheDocument();
    expect(within(kpis).getByText('Left Over')).toBeInTheDocument();

    // 3. Money Flow + Where Money Went
    expect(screen.getByText('Money Flow')).toBeInTheDocument();
    expect(screen.getByText('Where Money Went')).toBeInTheDocument();
    expect(screen.getByText('No activity in this range yet.')).toBeInTheDocument();

    // 4. Goals preview
    expect(await screen.findByText('Emergency Fund')).toBeInTheDocument();

    // 5. Daily Activity heatmap + Investments mini-card
    expect(screen.getByRole('group', { name: 'Daily activity heatmap' })).toBeInTheDocument();
    expect(screen.getByText('Top movers and watchlist')).toBeInTheDocument();
    // The ticker badge and the instrument name both read "AAPL".
    expect((await screen.findAllByText('AAPL')).length).toBeGreaterThan(0);

    // 6. Inline transactions preview
    expect(await screen.findByText('Fried rice')).toBeInTheDocument();
    expect(screen.getByText('Needs Category')).toBeInTheDocument();

    // Hero
    expect(screen.getByRole('button', { name: 'Customize' })).toBeInTheDocument();
  });

  it('persists a hidden section through PATCH /api/workspace', async () => {
    const fetchMock = stubApi();

    render(
      <WorkspaceProvider>
        <I18nProvider>
          <Dashboard />
        </I18nProvider>
      </WorkspaceProvider>,
    );

    fireEvent.click(await screen.findByRole('button', { name: 'Customize' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Customize dashboard')).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole('button', { name: 'Hide Goals' }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save layout' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/workspace',
        expect.objectContaining({ method: 'PATCH' }),
      );
    });

    const patch = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({
      dashboard_layout: {
        order: ['kpis', 'flow', 'goals', 'activity', 'investments', 'transactions'],
        hidden: ['goals'],
      },
    });

    // The saved layout is swapped straight back in, so the section disappears.
    await waitFor(() => {
      expect(screen.queryByText('Goals')).not.toBeInTheDocument();
    });
  });
});
