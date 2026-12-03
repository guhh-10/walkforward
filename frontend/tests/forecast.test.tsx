import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type {
  ForecastScenario,
  GoalsResponse,
  LifeEvent,
  MonteCarloResult,
  ShortTermForecast,
  WealthSimulation,
  Workspace,
} from '../src/api/types';
import { I18nProvider } from '../src/lib/i18n';
import { WorkspaceProvider } from '../src/lib/workspace';
import Forecast from '../src/pages/Forecast';

const WORKSPACE: Workspace = {
  user_name: 'Jane Doe',
  user_email: 'jane@example.com',
  currency: 'USD',
  locale: 'en',
  monthly_threshold: 2000,
  monthly_surplus: 2450,
  dashboard_layout: null,
};

const SCENARIOS: ForecastScenario[] = [
  {
    id: 1,
    name: 'Baseline Plan',
    monthly_savings: 1800,
    annual_return_pct: 7,
    inflation_pct: 2.8,
    income_growth_pct: 3.5,
    horizon_years: 30,
    include_major_outflows: true,
    is_baseline: true,
    created_at: '2026-01-01',
    life_events: [],
  },
];

const LIFE_EVENTS: LifeEvent[] = [
  {
    id: 7,
    scenario_id: 1,
    name: 'Home downpayment',
    icon: 'home',
    amount: 60000,
    event_date: '2027-06-01',
    is_enabled: true,
  },
];

const SHORT_TERM: ShortTermForecast = {
  model: 'SARIMAX',
  order: [1, 1, 1],
  seasonal_order: [0, 1, 1, 7],
  horizon_days: 90,
  seasonality: true,
  observed_series: [
    { date: '2026-11-30', value: 4200 },
    { date: '2026-12-01', value: 4350 },
  ],
  forecast_series: [
    {
      date: '2026-12-02',
      mean: 4400,
      ci80_low: 4000,
      ci80_high: 4800,
      ci95_low: 3800,
      ci95_high: 5000,
    },
  ],
  projected_90d_net: 12300,
  expected_inflow: 32000,
  expected_outflow: 19700,
  metrics: {
    origins: 30,
    mase: 0.42,
    wape: 36.8,
    mape: null,
    mape_excluded: 90,
    changes_sign: true,
    median_abs_error: 9067,
    abs_error_p25: 5200,
    abs_error_p75: 15400,
  },
  aic: 812.3,
  pvalue: 0.021,
  generated_at: '2026-12-03T08:30:00',
  warning: null,
};

const WEALTH_SIM: WealthSimulation = {
  projected_net_worth: 1284000,
  projected_net_worth_conservative: 1102000,
  projected_net_worth_optimistic: 1490000,
  total_net_inflows: 540000,
  compounded_growth: 384000,
  monthly_contribution: 2450,
  freedom_runway_years: 26.4,
  real_projected_net_worth: 980000,
  horizon_months: 60,
  points: [
    {
      date: '2026-12-01',
      label: '2026-12',
      baseline: 420000,
      conservative: 400000,
      optimistic: 440000,
    },
    {
      date: '2027-06-01',
      label: '2027-06',
      baseline: 620000,
      conservative: 590000,
      optimistic: 650000,
    },
    {
      date: '2027-12-01',
      label: '2027-12',
      baseline: 900000,
      conservative: 860000,
      optimistic: 940000,
    },
  ],
  milestones: [{ name: 'Hit 500,000', date: '2027-06-01', amount: 500000 }],
};

const MONTE_CARLO: MonteCarloResult = {
  runs: 1000,
  confidence_index_pct: 89.4,
  target_retirement_age: 65,
  recession_resilience_score: 78,
  recession_resilience_percentile: 82,
  emergency_coverage_months: 7.2,
  safe_floor_multiplier: 1.8,
  coverage_score: 72,
  safe_withdrawal_rate_pct: 4.1,
  swr_confidence_pct: 91.5,
  median_final: 1420000,
  p10_final: 620000,
  p90_final: 2480000,
  distribution: [{ year: 2031, p10: 620000, p50: 1420000, p90: 2480000 }],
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
  goals: [
    {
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
    },
    {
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
    },
  ],
};

function json(body: unknown): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function errorResponse(status: number, code: string, detail: string): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify({ detail, code }), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

interface StubOptions {
  shortTerm?: () => Promise<Response>;
}

function stubApi(options: StubOptions = {}) {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/api/forecasts/short-term')) {
      return options.shortTerm ? options.shortTerm() : json(SHORT_TERM);
    }
    if (url.includes('/api/forecasts/wealth/simulate')) return json(WEALTH_SIM);
    if (url.includes('/api/forecasts/monte-carlo')) return json(MONTE_CARLO);
    if (url.includes('/api/forecasts/scenarios')) return json(SCENARIOS);
    if (url.includes('/api/forecasts/life-events')) return json(LIFE_EVENTS);
    if (url.includes('/api/workspace')) return json(WORKSPACE);
    if (url.includes('/api/goals')) return json(GOALS);
    return json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderForecast() {
  return render(
    <WorkspaceProvider>
      <I18nProvider>
        <Forecast />
      </I18nProvider>
    </WorkspaceProvider>,
  );
}

/** Every wealth-simulate request body the page has issued, oldest first. */
function simulateBodies(fetchMock: ReturnType<typeof stubApi>): Record<string, unknown>[] {
  return fetchMock.mock.calls
    .filter(([url]) => url === '/api/forecasts/wealth/simulate')
    .map(([, init]) => JSON.parse(String(init?.body)) as Record<string, unknown>);
}

afterEach(() => vi.unstubAllGlobals());

describe('Forecast', () => {
  it('renders the KPI strip, trajectory, levers, cone, milestones and stress cards', async () => {
    stubApi();
    renderForecast();

    // Header + horizon pills.
    expect(await screen.findByRole('heading', { name: 'Forecasting' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '5Y' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'New Scenario' })).toBeInTheDocument();

    // KPI strip.
    expect(await screen.findByText('Projected Net Worth')).toBeInTheDocument();
    expect(screen.getByText('Monthly Cash Surplus')).toBeInTheDocument();
    expect(screen.getByText('Target Retirement')).toBeInTheDocument();
    expect(screen.getByText('Freedom Runway')).toBeInTheDocument();
    expect(await screen.findByText('Age 65')).toBeInTheDocument();

    // Trajectory card + its three model pills.
    expect(
      screen.getByRole('heading', { name: 'Wealth & Cash Flow Trajectory' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Baseline (7.0%)' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.getByRole('button', { name: 'Conservative (5.0%)' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Optimistic (9.0%)' })).toBeInTheDocument();

    // Scenario levers + scheduled life events.
    expect(screen.getByRole('heading', { name: 'Scenario Levers' })).toBeInTheDocument();
    expect(screen.getByRole('slider', { name: 'Monthly Savings' })).toBeInTheDocument();
    expect(screen.getByRole('slider', { name: 'Annual Portfolio Return' })).toBeInTheDocument();
    expect(screen.getByRole('slider', { name: 'Expected Inflation' })).toBeInTheDocument();
    expect(screen.getByRole('slider', { name: 'Income Merit Growth' })).toBeInTheDocument();
    expect(screen.getByText('Home downpayment')).toBeInTheDocument();
    expect(screen.getByText('1 Applied')).toBeInTheDocument();

    // Short-term cone.
    expect(screen.getByRole('heading', { name: 'Short-Term Cash Flow' })).toBeInTheDocument();
    expect(screen.getByText('SARIMAX 1,1,1 • 90-Day Horizon')).toBeInTheDocument();
    expect(screen.getByText('Auto-ARIMA Active')).toBeInTheDocument();
    expect(screen.getByText('0.42 MASE')).toBeInTheDocument();

    // Milestones pulled from the Goals domain.
    expect(
      screen.getByRole('heading', { name: 'Target Milestones & Funding Schedule' }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText('Emergency Fund')).length).toBeGreaterThan(0);
    expect((await screen.findAllByText('Mortgage Payoff')).length).toBeGreaterThan(0);

    // Stress test readout.
    expect(screen.getByRole('heading', { name: 'Stress Test & Resilience' })).toBeInTheDocument();
    expect(screen.getByText('1,000 Runs')).toBeInTheDocument();
    expect(screen.getByText('Run Deep Monte Carlo Analysis')).toBeInTheDocument();
  });

  it('updates the wealth trajectory in real time when a scenario lever moves', async () => {
    const fetchMock = stubApi();
    renderForecast();

    const slider = await screen.findByRole('slider', { name: 'Monthly Savings' });

    // The initial simulation posts the default $1,800 monthly contribution.
    await waitFor(() => {
      expect(simulateBodies(fetchMock)[0]?.monthly_savings).toBe(1800);
    });

    fireEvent.change(slider, { target: { value: '2500' } });

    // A new simulate request fires with the raised contribution (real-time lever).
    await waitFor(() => {
      const latest = simulateBodies(fetchMock).at(-1);
      expect(latest?.monthly_savings).toBe(2500);
    });

    // The signalled event flows through into the request body too.
    expect(simulateBodies(fetchMock).at(-1)?.life_events).toEqual([
      {
        name: 'Home downpayment',
        icon: 'home',
        amount: 60000,
        event_date: '2027-06-01',
        is_enabled: true,
      },
    ]);
  });

  it('switches the emphasised trajectory model from the segmented control', async () => {
    stubApi();
    renderForecast();

    const conservative = await screen.findByRole('button', { name: 'Conservative (5.0%)' });
    fireEvent.click(conservative);

    expect(conservative).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Baseline (7.0%)' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('degrades gracefully when the short-term cone lacks daily history', async () => {
    stubApi({
      shortTerm: () => errorResponse(409, 'INSUFFICIENT_DATA', 'Need at least 14 days of history.'),
    });
    renderForecast();

    expect(await screen.findByText('Not enough daily history yet')).toBeInTheDocument();
    expect(
      screen.getByText(/The ARIMA engine needs a few weeks of daily transactions/),
    ).toBeInTheDocument();
  });

  it('opens the Monte Carlo deep analysis drawer with the p10/p50/p90 distribution', async () => {
    stubApi();
    renderForecast();

    fireEvent.click(await screen.findByRole('button', { name: 'Run Deep Monte Carlo Analysis' }));

    const dialog = await screen.findByRole('dialog');
    expect(dialog).toHaveAttribute('aria-labelledby', 'mc-deep-title');
    expect(screen.getByRole('heading', { name: 'Monte Carlo Deep Analysis' })).toBeInTheDocument();
    expect(
      screen.getByText('1,000 simulated paths • p10 / p50 / p90 distribution'),
    ).toBeInTheDocument();

    // Percentile endpoints.
    expect(screen.getByText('Pessimistic (p10)')).toBeInTheDocument();
    expect(screen.getByText('Median (p50)')).toBeInTheDocument();
    expect(screen.getByText('Optimistic (p90)')).toBeInTheDocument();
    expect(screen.getByText('$620,000')).toBeInTheDocument();
    expect(screen.getByText('$1,420,000')).toBeInTheDocument();
    expect(screen.getByText('$2,480,000')).toBeInTheDocument();

    // Confidence footer.
    expect(screen.getByText('Retirement Confidence')).toBeInTheDocument();
    expect(screen.getByText('89.4%')).toBeInTheDocument();

    // Closing dismisses the drawer.
    fireEvent.click(screen.getAllByRole('button', { name: 'Close' })[0]);
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
  });
});
