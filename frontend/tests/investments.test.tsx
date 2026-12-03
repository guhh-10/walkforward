import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type {
  Account,
  AllocationResponse,
  Holding,
  HoldingsResponse,
  InvestmentActivity,
  InvestmentsSummary,
  MoversResponse,
  Workspace,
} from '../src/api/types';
import { I18nProvider } from '../src/lib/i18n';
import { WorkspaceProvider } from '../src/lib/workspace';
import Investments from '../src/pages/Investments';

const WORKSPACE: Workspace = {
  user_name: 'Jane Doe',
  user_email: 'jane@example.com',
  currency: 'USD',
  locale: 'en',
  monthly_threshold: 2000,
  monthly_surplus: 2450,
  dashboard_layout: null,
};

const ACCOUNTS: Account[] = [
  {
    id: 1,
    name: 'Brokerage',
    institution: 'Fidelity',
    account_type: 'investment',
    mask_last4: '4821',
    balance: 45200,
    apy_bps: 0,
    is_active: true,
    created_at: '2026-01-01',
  },
];

const VOO: Holding = {
  id: 1,
  account_id: 1,
  ticker: 'VOO',
  name: 'Vanguard S&P 500 ETF',
  asset_type: 'etf',
  asset_class: 'us_equities',
  shares: 40,
  avg_cost: 380,
  current_price: 420,
  total_value: 16800,
  cost_basis: 15200,
  return_amount: 1600,
  return_pct: 10.53,
  change_pct: 0.85,
  is_watchlist: false,
  updated_at: '2026-12-01T14:00:00Z',
};

const AAPL: Holding = {
  id: 2,
  account_id: 1,
  ticker: 'AAPL',
  name: 'Apple Inc.',
  asset_type: 'stock',
  asset_class: 'us_equities',
  shares: 30,
  avg_cost: 190,
  current_price: 210,
  total_value: 6300,
  cost_basis: 5700,
  return_amount: 600,
  return_pct: 10.53,
  change_pct: -1.2,
  is_watchlist: false,
  updated_at: '2026-12-01T14:00:00Z',
};

const BND: Holding = {
  id: 3,
  account_id: null,
  ticker: 'BND',
  name: 'Vanguard Total Bond Market ETF',
  asset_type: 'bond',
  asset_class: 'fixed_income',
  shares: 80,
  avg_cost: 75,
  current_price: 73,
  total_value: 5840,
  cost_basis: 6000,
  return_amount: -160,
  return_pct: -2.67,
  change_pct: 0.1,
  is_watchlist: false,
  updated_at: '2026-12-01T14:00:00Z',
};

const HOLDINGS: HoldingsResponse = {
  items: [VOO, AAPL, BND],
  total_count: 3,
  total_value: 28940,
};

const SUMMARY: InvestmentsSummary = {
  timeframe: 'YTD',
  total_portfolio_value: 48735,
  total_invested: 42000,
  cash_balance: 3200,
  unrealized_gains: 6735,
  unrealized_gains_pct: 16.03,
  period_return: 5120,
  period_return_pct: 11.7,
  benchmark_return_pct: 9.4,
  updated_at: '2026-12-01T14:00:00Z',
  source: 'live',
  series: [
    { date: '2026-01-02', portfolio: 42000, benchmark: 42000 },
    { date: '2026-06-01', portfolio: 45120, benchmark: 43890 },
    { date: '2026-12-01', portfolio: 48735, benchmark: 45948 },
  ],
};

const ALLOCATION: AllocationResponse = {
  slices: [
    { asset_class: 'us_equities', value: 23100, pct: 79.8, target_pct: 55 },
    { asset_class: 'intl_equities', value: 0, pct: 0, target_pct: 20 },
    { asset_class: 'fixed_income', value: 5840, pct: 20.2, target_pct: 15 },
    { asset_class: 'cash', value: 0, pct: 0, target_pct: 10 },
  ],
  total_value: 28940,
};

const MOVERS: MoversResponse = {
  mode: 'movers',
  items: [
    {
      id: 1,
      ticker: 'VOO',
      name: 'Vanguard S&P 500 ETF',
      price: 420,
      change_pct: 0.85,
      sparkline: [410, 415, 412, 420],
    },
    {
      id: 2,
      ticker: 'AAPL',
      name: 'Apple Inc.',
      price: 210,
      change_pct: -1.2,
      sparkline: [214, 213, 211, 210],
    },
  ],
};

const ACTIVITY: InvestmentActivity[] = [
  {
    id: 1,
    account_id: 1,
    ticker: 'VOO',
    action: 'BUY',
    shares: 5,
    price: 400,
    total: 2000,
    label: 'Brokerage',
    status: null,
    executed_at: '2026-11-28T14:00:00Z',
  },
  {
    id: 2,
    account_id: 1,
    ticker: 'AAPL',
    action: 'DRIP',
    shares: 0.5,
    price: 210,
    total: 105,
    label: 'Dividend',
    status: null,
    executed_at: '2026-11-20T14:00:00Z',
  },
];

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function text(body: string) {
  return Promise.resolve(new Response(body, { status: 200 }));
}

function stubApi() {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/api/workspace')) return json(WORKSPACE);
    if (url.includes('/api/accounts')) return json(ACCOUNTS);
    if (url.includes('/api/investments/allocation/targets')) return json(ALLOCATION);
    if (url.includes('/api/investments/allocation')) return json(ALLOCATION);
    if (url.includes('/api/investments/holdings')) {
      if (init?.method === 'POST') return json({ ...VOO, id: 9, ticker: 'MSFT' });
      return json(HOLDINGS);
    }
    if (url.includes('/api/investments/activity')) return json(ACTIVITY);
    if (url.includes('/api/investments/movers')) return json(MOVERS);
    if (url.includes('/api/investments/summary')) return json(SUMMARY);
    if (url.includes('/api/investments/sync')) {
      return json({
        updated: 3,
        symbols: ['VOO', 'AAPL', 'BND'],
        source: 'live',
        updated_at: null,
      });
    }
    if (url.includes('/api/investments/export'))
      return text('ticker,name\nVOO,Vanguard S&P 500 ETF');
    return json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderInvestments() {
  return render(
    <WorkspaceProvider>
      <I18nProvider>
        <Investments />
      </I18nProvider>
    </WorkspaceProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('Investments', () => {
  it('renders the portfolio hero, allocation, holdings and activity', async () => {
    stubApi();
    renderInvestments();

    expect(await screen.findByText('Total Portfolio Value')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Asset Allocation' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Holdings' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Recent Investment Activity' })).toBeInTheDocument();

    // The All filter reflects the live holdings count.
    expect(screen.getByRole('button', { name: 'All (3)' })).toBeInTheDocument();
    expect(screen.getByText('Showing 3 of 3 holdings')).toBeInTheDocument();

    // The three positions and the tickers are listed (names also appear in movers).
    expect((await screen.findAllByText('Vanguard S&P 500 ETF')).length).toBeGreaterThan(0);
    expect(screen.getAllByText('Apple Inc.').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Vanguard Total Bond Market ETF').length).toBeGreaterThan(0);
  });

  it('filters the holdings table by asset type', async () => {
    stubApi();
    renderInvestments();

    await screen.findAllByText('Vanguard S&P 500 ETF');
    fireEvent.click(screen.getByRole('button', { name: 'Stocks' }));

    expect(screen.getByText('Showing 1 of 3 holdings')).toBeInTheDocument();
  });

  it('refreshes live quotes through POST /api/investments/sync', async () => {
    const fetchMock = stubApi();
    renderInvestments();

    await screen.findByText('Total Portfolio Value');
    fireEvent.click(screen.getByRole('button', { name: 'Sync' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/investments/sync?force=true',
        expect.objectContaining({ method: 'POST' }),
      );
    });
  });

  it('creates a holding from the Add Holding modal', async () => {
    const fetchMock = stubApi();
    renderInvestments();

    await screen.findByText('Total Portfolio Value');
    fireEvent.click(screen.getByRole('button', { name: 'Add Holding' }));

    const dialog = await screen.findByRole('dialog');
    expect(dialog).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText('e.g. VOO'), { target: { value: 'msft' } });
    fireEvent.change(screen.getByPlaceholderText('e.g. Vanguard S&P 500 ETF'), {
      target: { value: 'Microsoft Corp.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Add holding/ }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/investments/holdings',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    const post = fetchMock.mock.calls.find(
      ([url, init]) => url === '/api/investments/holdings' && init?.method === 'POST',
    );
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
      ticker: 'msft',
      name: 'Microsoft Corp.',
      asset_type: 'etf',
      asset_class: 'us_equities',
    });
  });

  it('saves target weights through PUT /api/investments/allocation/targets', async () => {
    const fetchMock = stubApi();
    renderInvestments();

    await screen.findByText('Total Portfolio Value');
    fireEvent.click(screen.getByRole('button', { name: /View target weights/ }));

    const slider = await screen.findByRole('slider', { name: 'US Equities target weight' });
    fireEvent.change(slider, { target: { value: '60' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save targets' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/investments/allocation/targets',
        expect.objectContaining({ method: 'PUT' }),
      );
    });

    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({
      targets: [
        { asset_class: 'us_equities', target_pct: 60 },
        { asset_class: 'intl_equities', target_pct: 20 },
        { asset_class: 'fixed_income', target_pct: 15 },
        { asset_class: 'cash', target_pct: 10 },
      ],
    });
  });

  it('exports the holdings CSV', async () => {
    const fetchMock = stubApi();
    const createObjectURL = vi.fn(() => 'blob:holdings');
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', {
      value: createObjectURL,
      configurable: true,
      writable: true,
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      value: revokeObjectURL,
      configurable: true,
      writable: true,
    });

    renderInvestments();

    await screen.findByText('Total Portfolio Value');
    fireEvent.click(screen.getByRole('button', { name: 'Export to CSV' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/investments/export',
        expect.objectContaining({ method: 'GET' }),
      );
    });
    expect(createObjectURL).toHaveBeenCalled();
  });
});
