import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.forecast import (
    ForecastOut,
    LifeEventIn,
    LifeEventOut,
    MonteCarloIn,
    MonteCarloOut,
    ScenarioIn,
    ScenarioOut,
    ScenarioUpdate,
    ShortTermForecastOut,
    WealthSimulateIn,
    WealthSimulationOut,
)
from app.services import forecast_service, scenario_service, simulation_service

router = APIRouter(prefix="/api/forecasts", tags=["forecasts"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=ForecastOut)
def create_forecast(db: DbSession) -> ForecastOut:
    """Generate next month's expenditure forecast on demand (nothing is stored)."""
    return forecast_service.generate_forecast(db, dt.date.today())


# --------------------------------------------------------------------------- #
# Forecasting v2 (§4.5)
# --------------------------------------------------------------------------- #
@router.get("/short-term", response_model=ShortTermForecastOut)
def short_term_forecast(
    db: DbSession,
    horizon_days: Annotated[int, Query(ge=7, le=180)] = 90,
    seasonality: Annotated[bool, Query()] = True,
) -> ShortTermForecastOut:
    """90-day ARIMA/SARIMAX operating cashflow cone with 80% & 95% bands."""
    return forecast_service.short_term(
        db, horizon_days=horizon_days, seasonality=seasonality
    )


@router.post("/wealth/simulate", response_model=WealthSimulationOut)
def wealth_simulate(body: WealthSimulateIn, db: DbSession) -> WealthSimulationOut:
    """Stateless Baseline / Conservative / Optimistic wealth projection."""
    return simulation_service.simulate(db, body)


@router.post("/monte-carlo", response_model=MonteCarloOut)
def monte_carlo(body: MonteCarloIn, db: DbSession) -> MonteCarloOut:
    """1,000-run Monte Carlo stress test, resilience scores and the SWR."""
    return simulation_service.monte_carlo(db, body)


@router.get("/scenarios", response_model=list[ScenarioOut])
def list_scenarios(db: DbSession) -> list[ScenarioOut]:
    return scenario_service.list_scenarios(db)


@router.post(
    "/scenarios", response_model=ScenarioOut, status_code=status.HTTP_201_CREATED
)
def create_scenario(body: ScenarioIn, db: DbSession) -> ScenarioOut:
    return scenario_service.create_scenario(db, body)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioOut)
def get_scenario(scenario_id: int, db: DbSession) -> ScenarioOut:
    return scenario_service.get_scenario(db, scenario_id)


@router.put("/scenarios/{scenario_id}", response_model=ScenarioOut)
def update_scenario(
    scenario_id: int, body: ScenarioUpdate, db: DbSession
) -> ScenarioOut:
    return scenario_service.update_scenario(db, scenario_id, body)


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(scenario_id: int, db: DbSession) -> Response:
    scenario_service.delete_scenario(db, scenario_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/life-events", response_model=list[LifeEventOut])
def list_life_events(
    db: DbSession,
    scenario_id: Annotated[int | None, Query()] = None,
) -> list[LifeEventOut]:
    return scenario_service.list_life_events(db, scenario_id)


@router.post(
    "/life-events", response_model=LifeEventOut, status_code=status.HTTP_201_CREATED
)
def create_life_event(body: LifeEventIn, db: DbSession) -> LifeEventOut:
    return scenario_service.create_life_event(db, body)


@router.delete("/life-events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_life_event(event_id: int, db: DbSession) -> Response:
    scenario_service.delete_life_event(db, event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
