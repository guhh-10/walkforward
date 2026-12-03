// DTOs mirroring the FastAPI schemas (backend/app/schemas).

export type TransactionType = 'income' | 'expense';
export type ClassificationStatus = 'PREDICTED' | 'CONFIRMED' | 'MANUALLY_CORRECTED';
export type SettlementStatus = 'CLEARED' | 'PENDING';
/** A single `status` query param accepts both settlement and ML-review states. */
export type StatusFilter = SettlementStatus | ClassificationStatus;
export type SortBy = 'date' | 'amount';
export type SortDir = 'asc' | 'desc';

export type Currency = 'USD' | 'IDR';
export type Locale = 'en' | 'id';

export interface CategoryBreakdownItem {
  category_id: number;
  name: string;
  type: TransactionType;
  total: number;
  /** Share of the total for this category's own type, 0-100. */
  pct: number;
}

export interface MonthlySummary {
  month: string; // YYYY-MM
  income: number;
  expense: number;
  net: number;
  by_category: CategoryBreakdownItem[];
}

export interface TrendPoint {
  month: string; // YYYY-MM
  income: number;
  expense: number;
  net: number;
}

export interface Category {
  id: number;
  name: string;
  type: TransactionType;
  is_default: boolean;
  created_at: string;
}

export interface Classification {
  predicted_category_id: number;
  predicted_category: string;
  /** Model probability for the predicted category, 0-1. */
  confidence: number;
  status: ClassificationStatus;
  /** Version tag of the model that produced the prediction, or null. */
  model_version: string | null;
}

export interface TransactionOut {
  id: number;
  amount: number;
  type: TransactionType;
  date: string; // YYYY-MM-DD
  txn_time: string | null; // HH:MM:SS
  description: string;
  note: string | null;
  fee: number;
  settlement_status: SettlementStatus;
  category_id: number;
  category_name: string;
  account_id: number | null;
  account_name: string | null;
  account_mask: string | null;
  is_future: boolean;
  classification: Classification | null;
  created_at: string;
  updated_at: string;
}

/** Request body for creating or replacing a transaction (PUT replaces all fields). */
export interface TransactionInput {
  amount: number;
  type: TransactionType;
  date: string; // YYYY-MM-DD
  description: string;
  category_id?: number | null;
  account_id?: number | null;
  settlement_status?: SettlementStatus | null;
  txn_time?: string | null;
  note?: string | null;
  fee?: number | null;
}

export interface Account {
  id: number;
  name: string;
  institution: string | null;
  account_type: AccountType;
  mask_last4: string | null;
  balance: number;
  apy_bps: number;
  is_active: boolean;
  created_at: string;
}

export type AccountType = 'checking' | 'credit' | 'savings' | 'brokerage';

export interface AccountInput {
  name: string;
  institution?: string | null;
  account_type: AccountType;
  mask_last4?: string | null;
  balance?: number;
  apy_bps?: number;
  is_active?: boolean;
}

export interface TransactionPage {
  items: TransactionOut[];
  total: number;
  page: number;
  page_size: number;
}

export interface TransactionQuery {
  from?: string;
  to?: string;
  type?: TransactionType;
  category_id?: number;
  q?: string;
  status?: StatusFilter;
  needs_category?: boolean;
  account_ids?: number[];
  sort_by?: SortBy;
  sort_dir?: SortDir;
  page?: number;
  page_size?: number;
}

export type BulkActionKind = 'categorize' | 'confirm' | 'delete';

export interface BulkAction {
  action: BulkActionKind;
  ids: number[];
  category_id?: number | null;
}

export interface BulkResult {
  updated: number;
}

export interface Workspace {
  user_name: string;
  user_email: string | null;
  currency: Currency;
  locale: Locale;
  monthly_threshold: number;
  monthly_surplus: number;
  dashboard_layout: Record<string, unknown> | null;
}

export type WorkspaceUpdate = Partial<Omit<Workspace, 'dashboard_layout'>> & {
  dashboard_layout?: Record<string, unknown> | null;
};

export interface CashflowPoint {
  date: string; // YYYY-MM-DD bucket start
  money_in: number;
  money_out: number;
  net: number;
  cumulative_net: number;
}

export interface CashflowSeries {
  bucket: 'day' | 'week';
  date_from: string;
  date_to: string;
  total_in: number;
  total_out: number;
  total_net: number;
  points: CashflowPoint[];
}

/** Ranges offered by the Dashboard's Money Flow / KPI controls. */
export type DashboardRange = '7D' | '30D' | '90D' | 'YTD' | '1Y';

export interface PeriodDelta {
  diff: number;
  /** Relative change in percent; null when the previous value was zero. */
  pct: number | null;
}

export interface PeriodDeltas {
  money_in: PeriodDelta;
  money_out: PeriodDelta;
  left_over: PeriodDelta;
}

export interface PeriodCategorySlice {
  /** null for the rolled-up "Other" slice. */
  category_id: number | null;
  name: string;
  total: number;
  pct: number;
}

export interface PeriodSummary {
  range: string;
  date_from: string; // YYYY-MM-DD
  date_to: string; // YYYY-MM-DD
  money_in: number;
  money_out: number;
  left_over: number;
  savings_rate_pct: number | null;
  /** Workspace monthly spending threshold, in major units. */
  threshold: number;
  prev_period_deltas: PeriodDeltas;
  by_category: PeriodCategorySlice[];
}

export interface HeatmapDay {
  date: string; // YYYY-MM-DD
  inflow: number;
  outflow: number;
  event_count: number;
  /** 0 (no activity) .. 4 (busiest quartile). */
  intensity: number;
}

export interface ActivityHeatmap {
  date_from: string; // YYYY-MM-DD
  date_to: string; // YYYY-MM-DD
  max_outflow: number;
  days: HeatmapDay[];
}

export type HorizonType = 'short' | 'long';

export interface GoalPreviewItem {
  id: number;
  name: string;
  icon: string;
  horizon_type: HorizonType;
  current: number;
  target: number;
  /** current / target, 0-100. */
  pct: number;
  monthly_allocation: number;
  target_date: string | null; // YYYY-MM-DD
}

export interface GoalsPreview {
  items: GoalPreviewItem[];
  total_count: number;
  funded_pct: number;
}

export interface NextMilestone {
  goal_id: number;
  name: string;
  icon: string;
  projected_date: string | null; // YYYY-MM-DD
  remaining: number;
}

/** A savings goal plus its computed pacing fields (§4.4). */
export interface Goal {
  id: number;
  name: string;
  icon: string;
  horizon_type: HorizonType;
  current: number;
  target: number;
  pct: number;
  monthly_allocation: number;
  target_date: string | null;
  account_id: number | null;
  is_archived: boolean;
  created_at: string;
  months_remaining: number | null;
  required_monthly: number;
  pacing_delta: number;
  projected_completion_date: string | null; // YYYY-MM-DD
  on_track: boolean;
}

/** The Goals page payload: KPI summary plus every active goal. */
export interface GoalsResponse {
  total_target_capital: number;
  currently_funded: number;
  funded_pct: number;
  monthly_allocation_total: number;
  on_track_count: number;
  total_count: number;
  next_milestone: NextMilestone | null;
  goals: Goal[];
}

export interface GoalInput {
  name: string;
  icon?: string;
  horizon_type: HorizonType;
  target?: number;
  current?: number;
  monthly_allocation?: number;
  target_date?: string | null;
  account_id?: number | null;
}

export type GoalUpdate = Partial<GoalInput> & { is_archived?: boolean };

export type ContributionSource = 'automated' | 'manual';

export interface GoalContributionInput {
  amount: number;
  contribution_date: string; // YYYY-MM-DD
  source?: ContributionSource;
  note?: string | null;
}

export interface GoalContribution {
  id: number;
  goal_id: number;
  amount: number;
  contribution_date: string; // YYYY-MM-DD
  source: ContributionSource;
  note: string | null;
}

/** One slider value; the backend stores integer cents. */
export interface AllocationItem {
  goal_id: number;
  monthly_allocation_cents: number;
}

export interface AllocationsInput {
  allocations: AllocationItem[];
}

export interface MilestoneItem {
  goal_id: number;
  name: string;
  icon: string;
  projected_date: string | null; // YYYY-MM-DD
  on_track: boolean;
  target: number;
}

export interface AllocationsResult {
  monthly_surplus: number;
  allocated_total: number;
  unallocated_cushion: number;
  timeline: MilestoneItem[];
}

export interface RebalanceChange {
  goal_id: number;
  name: string;
  before: number;
  after: number;
}

export interface RebalanceResult extends AllocationsResult {
  feasible: boolean;
  changes: RebalanceChange[];
}

export type AssetType = 'stock' | 'etf' | 'bond' | 'cash';

export interface HoldingPreview {
  ticker: string;
  name: string;
  asset_type: AssetType;
  price: number;
  /** vs. previous close; null when there is no prior close. */
  change_pct: number | null;
  sparkline: number[]; // recent closes, oldest first
}

export interface InvestmentsPreview {
  total_portfolio_value: number;
  movers: HoldingPreview[];
  watchlist: HoldingPreview[];
}

// ---------- Investments page (§4.3) ----------

export type AssetClass = 'us_equities' | 'intl_equities' | 'fixed_income' | 'cash';
export type Timeframe = '1D' | '1W' | '1M' | '3M' | 'YTD' | '1Y' | 'ALL';
export type MoverMode = 'movers' | 'watchlist';
export type SyncSource = 'live' | 'cache';
export type InvestmentAction = 'BUY' | 'SELL' | 'DRIP' | 'DEPOSIT' | 'WITHDRAWAL';

/** A holding or watchlist entry with its cost-basis and return numbers. */
export interface Holding {
  id: number;
  account_id: number | null;
  ticker: string;
  name: string;
  asset_type: AssetType;
  asset_class: AssetClass;
  shares: number;
  avg_cost: number;
  current_price: number;
  total_value: number;
  cost_basis: number;
  return_amount: number;
  /** null when the cost basis is zero. */
  return_pct: number | null;
  change_pct: number | null;
  is_watchlist: boolean;
  updated_at: string;
}

export interface HoldingsResponse {
  items: Holding[];
  total_count: number;
  total_value: number;
}

export interface HoldingInput {
  ticker: string;
  name: string;
  asset_type: AssetType;
  asset_class: AssetClass;
  shares?: number;
  avg_cost?: number;
  current_price?: number;
  account_id?: number | null;
  is_watchlist?: boolean;
}

export type HoldingUpdateInput = Partial<Omit<HoldingInput, 'ticker'>>;

export interface AllocationSlice {
  asset_class: AssetClass;
  value: number;
  pct: number;
  target_pct: number;
}

export interface AllocationResponse {
  slices: AllocationSlice[];
  total_value: number;
}

export interface AllocationTargetInput {
  asset_class: AssetClass;
  target_pct: number;
}

export interface AllocationTargetsInput {
  targets: AllocationTargetInput[];
}

export interface SeriesPoint {
  date: string; // YYYY-MM-DD
  portfolio: number;
  benchmark: number;
}

/** The Investments hero: totals, returns and the portfolio vs. benchmark curve. */
export interface InvestmentsSummary {
  timeframe: Timeframe;
  total_portfolio_value: number;
  total_invested: number;
  cash_balance: number;
  unrealized_gains: number;
  unrealized_gains_pct: number | null;
  period_return: number;
  period_return_pct: number | null;
  benchmark_return_pct: number | null;
  updated_at: string | null;
  source: SyncSource;
  series: SeriesPoint[];
}

export interface Mover {
  id: number;
  ticker: string;
  name: string;
  price: number;
  change_pct: number | null;
  sparkline: number[];
}

export interface MoversResponse {
  mode: MoverMode;
  items: Mover[];
}

export interface InvestmentActivity {
  id: number;
  account_id: number | null;
  ticker: string | null;
  action: InvestmentAction;
  shares: number;
  price: number;
  total: number;
  label: string | null;
  status: string | null;
  executed_at: string;
}

export interface InvestmentActivityInput {
  action: InvestmentAction;
  ticker?: string | null;
  shares?: number;
  price?: number;
  total?: number;
  label?: string | null;
  status?: string | null;
  account_id?: number | null;
  executed_at?: string | null;
}

export interface SyncResult {
  updated: number;
  symbols: string[];
  source: SyncSource;
  updated_at: string | null;
}

export interface ClassMetrics {
  category_id: number;
  name: string;
  /** null when the class had no examples in the test set. */
  precision: number | null;
  recall: number | null;
  f1: number | null;
  support: number;
}

export interface ConfusionMatrix {
  labels: string[];
  /** Rows are actual categories, columns are predicted categories. */
  matrix: number[][];
}

export interface EvaluationMetrics {
  accuracy: number;
  macro_f1: number;
  weighted_f1: number;
  per_class: ClassMetrics[];
  confusion_matrix: ConfusionMatrix;
  n_train: number;
  n_test: number;
  test_size: number;
  seed: number;
  warnings: string[];
}

export interface Evaluation {
  version_tag: string;
  algorithm: string;
  trained_at: string;
  dataset_size: number;
  metrics: EvaluationMetrics;
}

export type Reliability = 'low' | 'medium' | 'high';

export interface ModelMetrics {
  mae: number;
  rmse: number;
  /** Percent; null when every backtest actual was zero. */
  mape: number | null;
  mape_excluded: number;
  /** MAE / naive(lag-1) MAE; < 1 beats a random walk. Null on a constant series. */
  mase: number | null;
  /** Percent; sum(|error|) / sum(|actual|). */
  wape: number;
}

export interface Forecast {
  target_month: string; // YYYY-MM
  selected_model: string;
  reliability: Reliability;
  method: 'empirical_quantile' | 't_approximation';
  optimistic: number;
  baseline: number;
  conservative: number;
  warning: string | null;
  history_start: string; // YYYY-MM
  history_months: number;
  backtest: {
    per_model: Record<string, ModelMetrics>;
    residuals_used: number;
  };
}

// ---------- Forecasting v2 (§4.5) ----------
export type ForecastHorizon = '1Y' | '3Y' | '5Y' | '10Y' | 'Retirement';

export interface ForecastSeriesPoint {
  date: string; // YYYY-MM-DD
  value: number;
}

/** One step of the 90-day ARIMA cone with both confidence intervals. */
export interface ForecastPoint {
  date: string; // YYYY-MM-DD
  mean: number;
  ci80_low: number;
  ci80_high: number;
  ci95_low: number;
  ci95_high: number;
}

/** Walk-forward backtest telemetry for the daily cone (spec A). */
export interface ShortTermMetrics {
  origins: number;
  /** MAE / naive(lag-1) MAE; below 1 beats a random walk. Null on a flat series. */
  mase: number | null;
  /** Percent; sum(|error|) / sum(|actual|). */
  wape: number;
  /** Percent; null whenever the net series changes sign (MAPE is invalid then). */
  mape: number | null;
  mape_excluded: number;
  changes_sign: boolean;
  /** Major units; the robust central error (median of |error|) and its IQR. */
  median_abs_error: number;
  abs_error_p25: number;
  abs_error_p75: number;
}

/** Short-term operating cashflow cone (§4.5.1). */
export interface ShortTermForecast {
  model: string;
  order: number[];
  seasonal_order: number[] | null;
  horizon_days: number;
  seasonality: boolean;
  observed_series: ForecastSeriesPoint[];
  forecast_series: ForecastPoint[];
  projected_90d_net: number;
  expected_inflow: number;
  expected_outflow: number;
  metrics: ShortTermMetrics | null;
  aic: number | null;
  pvalue: number | null;
  generated_at: string;
  warning: string | null;
}

/** A life event fed to the stateless simulation endpoints. */
export interface LifeEventInput {
  name: string;
  icon?: string;
  amount: number;
  event_date: string; // YYYY-MM-DD
  is_enabled?: boolean;
}

export interface WealthSimulateInput {
  monthly_savings: number;
  annual_return_pct: number;
  inflation_pct?: number;
  income_growth_pct?: number;
  horizon?: ForecastHorizon;
  include_major_outflows?: boolean;
  life_events?: LifeEventInput[];
  milestone_targets?: number[];
  starting_net_worth?: number | null;
  annual_expenses?: number | null;
}

/** A yearly curve point; the three models share one x-axis. */
export interface TrajectoryPoint {
  date: string; // YYYY-MM-DD
  label: string; // YYYY-MM
  baseline: number;
  conservative: number;
  optimistic: number;
}

export interface MilestoneCrossing {
  name: string;
  date: string; // YYYY-MM-DD
  amount: number;
}

/** Baseline / Conservative / Optimistic wealth projection (§4.5.2). */
export interface WealthSimulation {
  projected_net_worth: number;
  projected_net_worth_conservative: number;
  projected_net_worth_optimistic: number;
  total_net_inflows: number;
  compounded_growth: number;
  monthly_contribution: number;
  freedom_runway_years: number;
  real_projected_net_worth: number;
  horizon_months: number;
  points: TrajectoryPoint[];
  milestones: MilestoneCrossing[];
}

export interface MonteCarloInput {
  starting_net_worth?: number | null;
  monthly_savings?: number;
  annual_return_pct?: number;
  annual_vol_pct?: number;
  inflation_pct?: number;
  current_age?: number;
  target_retirement_age?: number;
  target_net_worth?: number | null;
  monthly_expenses?: number | null;
  liquid_reserves?: number | null;
  runs?: number;
  seed?: number;
  recession_shock?: boolean;
}

export interface DistributionPoint {
  year: number;
  p10: number;
  p50: number;
  p90: number;
}

/** 1,000-run stress test & resilience readout (§4.5.3). */
export interface MonteCarloResult {
  runs: number;
  confidence_index_pct: number;
  target_retirement_age: number;
  recession_resilience_score: number;
  recession_resilience_percentile: number;
  emergency_coverage_months: number;
  safe_floor_multiplier: number;
  coverage_score: number;
  safe_withdrawal_rate_pct: number;
  swr_confidence_pct: number;
  median_final: number;
  p10_final: number;
  p90_final: number;
  distribution: DistributionPoint[];
}

export interface LifeEvent {
  id: number;
  scenario_id: number;
  name: string;
  icon: string;
  amount: number;
  event_date: string; // YYYY-MM-DD
  is_enabled: boolean;
}

/** A persisted scenario plus its scheduled life events (§4.5.4). */
export interface ForecastScenario {
  id: number;
  name: string;
  monthly_savings: number;
  annual_return_pct: number;
  inflation_pct: number;
  income_growth_pct: number;
  horizon_years: number;
  include_major_outflows: boolean;
  is_baseline: boolean;
  created_at: string;
  life_events: LifeEvent[];
}

export interface ScenarioInput {
  name: string;
  monthly_savings?: number;
  annual_return_pct?: number;
  inflation_pct?: number;
  income_growth_pct?: number;
  horizon_years?: number;
  include_major_outflows?: boolean;
  is_baseline?: boolean;
}

export interface LifeEventInputCreate extends LifeEventInput {
  scenario_id: number;
}
