import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type {
  Account,
  AllocationsResult,
  Goal,
  GoalsResponse,
  RebalanceResult,
  Workspace,
} from '../src/api/types';
import { I18nProvider } from '../src/lib/i18n';
import { WorkspaceProvider } from '../src/lib/workspace';
import Goals from '../src/pages/Goals';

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
    name: 'HY Cash Reserve',
    institution: 'Bank',
    account_type: 'savings',
    mask_last4: '4821',
    balance: 23400,
    apy_bps: 485,
    is_active: true,
    created_at: '2026-01-01',
  },
];

const EMERGENCY: Goal = {
  id: 1,
  name: 'Emergency Fund',
  icon: 'savings',
  horizon_type: 'short',
  current: 23400,
  target: 25000,
  pct: 93.6,
  monthly_allocation: 450,
  target_date: '2026-06-01',
  account_id: 1,
  is_archived: false,
  created_at: '2026-01-01',
  months_remaining: 6,
  required_monthly: 300,
  pacing_delta: 150,
  projected_completion_date: '2026-06-01',
  on_track: true,
};

const MORTGAGE: Goal = {
  id: 2,
  name: 'Mortgage Payoff',
  icon: 'flag',
  horizon_type: 'long',
  current: 72000,
  target: 185000,
  pct: 38.9,
  monthly_allocation: 800,
  target_date: '2032-08-01',
  account_id: null,
  is_archived: false,
  created_at: '2026-01-01',
  months_remaining: 78,
  required_monthly: 920,
  pacing_delta: -120,
  projected_completion_date: '2033-11-01',
  on_track: false,
};

const GOALS: GoalsResponse = {
  total_target_capital: 210000,
  currently_funded: 95400,
  funded_pct: 45.4,
  monthly_allocation_total: 1250,
  on_track_count: 1,
  total_count: 2,
  next_milestone: {
    goal_id: 1,
    name: 'Emergency Fund',
    icon: 'savings',
    projected_date: '2026-06-01',
    remaining: 1600,
  },
  goals: [EMERGENCY, MORTGAGE],
};

const ALLOCATIONS: AllocationsResult = {
  monthly_surplus: 2450,
  allocated_total: 1250,
  unallocated_cushion: 1200,
  timeline: [],
};

const REBALANCE: RebalanceResult = {
  ...ALLOCATIONS,
  feasible: true,
  changes: [{ goal_id: 2, name: 'Mortgage Payoff', before: 800, after: 920 }],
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
  const fetchMock = vi.fn((input: RequestInfo | URL, _init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/api/workspace')) return json(WORKSPACE);
    if (url.includes('/api/accounts')) return json(ACCOUNTS);
    if (url === '/api/goals/allocations') return json(ALLOCATIONS);
    if (url === '/api/goals/rebalance') return json(REBALANCE);
    if (url.includes('/contributions')) return json([]);
    if (url === '/api/goals') return json(GOALS);
    return json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderGoals() {
  return render(
    <WorkspaceProvider>
      <I18nProvider>
        <Goals />
      </I18nProvider>
    </WorkspaceProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('Goals', () => {
  it('renders the KPI strip, milestone cards and the allocation panel', async () => {
    stubApi();
    renderGoals();

    expect(await screen.findByText('Total Target Capital')).toBeInTheDocument();
    expect(screen.getByText('Currently Funded')).toBeInTheDocument();
    expect(screen.getByText('Projected On-Track')).toBeInTheDocument();
    expect(screen.getByText('Next Milestone')).toBeInTheDocument();

    expect(screen.getByRole('heading', { name: 'Target Milestones' })).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Monthly Surplus & Goal Allocation' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Milestone Timeline' })).toBeInTheDocument();

    // Goal names appear on the cards, the sliders and the timeline.
    expect((await screen.findAllByText('Emergency Fund')).length).toBeGreaterThan(0);
    expect((await screen.findAllByText('Mortgage Payoff')).length).toBeGreaterThan(0);

    // The "All" filter reflects the live goal count.
    expect(screen.getByRole('button', { name: 'All (2)' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Auto-Rebalance Pace' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save Allocation' })).toBeInTheDocument();
  });

  it('filters the milestone grid by horizon', async () => {
    stubApi();
    renderGoals();

    await screen.findAllByText('Emergency Fund');
    fireEvent.click(screen.getByRole('button', { name: 'Long Term' }));

    // Only the long-term goal stays in the grid, and the counter follows.
    expect(screen.getByTestId('goals-count')).toHaveTextContent('Showing 1 of 2 goals');
    expect(screen.getAllByRole('article')).toHaveLength(1);
  });

  it('persists slider values through PUT /api/goals/allocations', async () => {
    const fetchMock = stubApi();
    renderGoals();

    const slider = await screen.findByRole('slider', {
      name: 'Emergency Fund monthly allocation',
    });
    fireEvent.change(slider, { target: { value: '100000' } });

    fireEvent.click(screen.getByRole('button', { name: 'Save Allocation' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/goals/allocations',
        expect.objectContaining({ method: 'PUT' }),
      );
    });

    const call = fetchMock.mock.calls.find(([url]) => url === '/api/goals/allocations');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      allocations: [
        { goal_id: 1, monthly_allocation_cents: 100000 },
        { goal_id: 2, monthly_allocation_cents: 80000 },
      ],
    });

    expect(await screen.findByText('Allocation saved.')).toBeInTheDocument();
  });

  it('runs the auto-rebalance solver through POST /api/goals/rebalance', async () => {
    const fetchMock = stubApi();
    renderGoals();

    fireEvent.click(await screen.findByRole('button', { name: 'Auto-Rebalance Pace' }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/goals/rebalance',
        expect.objectContaining({ method: 'POST' }),
      );
    });

    expect(await screen.findByText('Pacing rebalanced across all goals.')).toBeInTheDocument();
  });
});
