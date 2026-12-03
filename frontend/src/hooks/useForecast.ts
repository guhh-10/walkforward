import { useCallback } from 'react';
import {
  createForecast,
  getShortTermForecast,
  listLifeEvents,
  listScenarios,
  runMonteCarlo,
  simulateWealth,
} from '../api/forecast';
import type {
  Forecast,
  ForecastScenario,
  LifeEvent,
  MonteCarloInput,
  MonteCarloResult,
  ShortTermForecast,
  WealthSimulateInput,
  WealthSimulation,
} from '../api/types';
import { useApi, type Query } from './useApi';

type Fetcher<T> = (signal: AbortSignal) => Promise<T>;

const fetchForecast: Fetcher<Forecast> = (signal) => createForecast(signal);

/** The legacy monthly expenditure forecast (kept for backwards compatibility). */
export function useForecast(): Query<Forecast> {
  return useApi(fetchForecast);
}

/** 90-day ARIMA/SARIMAX operating cashflow cone. */
export function useShortTermForecast(
  horizonDays: number,
  seasonality: boolean,
): Query<ShortTermForecast> {
  const fetcher = useCallback(
    (signal: AbortSignal) => getShortTermForecast(horizonDays, seasonality, signal),
    [horizonDays, seasonality],
  );
  return useApi(fetcher);
}

/**
 * Wealth projection driven by the Scenario Levers. The body is serialised so
 * the fetcher identity only changes when a value actually changes, which keeps
 * the trajectory updating in real time without refetching on every render.
 */
export function useWealthSimulation(input: WealthSimulateInput): Query<WealthSimulation> {
  const key = JSON.stringify(input);
  const fetcher = useCallback(
    (signal: AbortSignal) => simulateWealth(JSON.parse(key) as WealthSimulateInput, signal),
    [key],
  );
  return useApi(fetcher);
}

/** Monte Carlo stress test keyed the same way as the wealth simulation. */
export function useMonteCarlo(input: MonteCarloInput): Query<MonteCarloResult> {
  const key = JSON.stringify(input);
  const fetcher = useCallback(
    (signal: AbortSignal) => runMonteCarlo(JSON.parse(key) as MonteCarloInput, signal),
    [key],
  );
  return useApi(fetcher);
}

/** Every persisted scenario, each with its scheduled life events. */
export function useScenarios(): Query<ForecastScenario[]> {
  const fetcher = useCallback((signal: AbortSignal) => listScenarios(signal), []);
  return useApi(fetcher);
}

/** Life events, optionally scoped to one scenario. */
export function useLifeEvents(scenarioId?: number): Query<LifeEvent[]> {
  const fetcher = useCallback(
    (signal: AbortSignal) => listLifeEvents(scenarioId, signal),
    [scenarioId],
  );
  return useApi(fetcher);
}
