import { request } from './client';
import type {
  Forecast,
  ForecastScenario,
  LifeEvent,
  LifeEventInputCreate,
  MonteCarloInput,
  MonteCarloResult,
  ScenarioInput,
  ShortTermForecast,
  WealthSimulateInput,
  WealthSimulation,
} from './types';

/** Generates a fresh monthly forecast on the server; nothing is stored. */
export function createForecast(signal?: AbortSignal): Promise<Forecast> {
  return request('/forecasts', { method: 'POST', signal });
}

/** 90-day ARIMA/SARIMAX operating cashflow cone (§4.5.1). */
export function getShortTermForecast(
  horizonDays: number,
  seasonality: boolean,
  signal?: AbortSignal,
): Promise<ShortTermForecast> {
  return request('/forecasts/short-term', {
    params: { horizon_days: horizonDays, seasonality },
    signal,
  });
}

/** Stateless Baseline / Conservative / Optimistic wealth projection (§4.5.2). */
export function simulateWealth(
  body: WealthSimulateInput,
  signal?: AbortSignal,
): Promise<WealthSimulation> {
  return request('/forecasts/wealth/simulate', { method: 'POST', body, signal });
}

/** 1,000-run Monte Carlo stress test and safe withdrawal rate (§4.5.3). */
export function runMonteCarlo(
  body: MonteCarloInput,
  signal?: AbortSignal,
): Promise<MonteCarloResult> {
  return request('/forecasts/monte-carlo', { method: 'POST', body, signal });
}

export function listScenarios(signal?: AbortSignal): Promise<ForecastScenario[]> {
  return request('/forecasts/scenarios', { signal });
}

export function createScenario(
  body: ScenarioInput,
  signal?: AbortSignal,
): Promise<ForecastScenario> {
  return request('/forecasts/scenarios', { method: 'POST', body, signal });
}

export function updateScenario(
  id: number,
  body: Partial<ScenarioInput>,
  signal?: AbortSignal,
): Promise<ForecastScenario> {
  return request(`/forecasts/scenarios/${id}`, { method: 'PUT', body, signal });
}

export function deleteScenario(id: number): Promise<void> {
  return request(`/forecasts/scenarios/${id}`, { method: 'DELETE' });
}

export function listLifeEvents(scenarioId?: number, signal?: AbortSignal): Promise<LifeEvent[]> {
  return request('/forecasts/life-events', {
    params: { scenario_id: scenarioId },
    signal,
  });
}

export function createLifeEvent(body: LifeEventInputCreate): Promise<LifeEvent> {
  return request('/forecasts/life-events', { method: 'POST', body });
}

export function deleteLifeEvent(id: number): Promise<void> {
  return request(`/forecasts/life-events/${id}`, { method: 'DELETE' });
}
