"""Scenario & life-event persistence for Forecasting v2 (§4.5.4)."""

from sqlalchemy.orm import Session

from app.models import ForecastScenario, LifeEvent
from app.repositories import forecast_repository
from app.schemas.forecast import (
    LifeEventIn,
    LifeEventOut,
    ScenarioIn,
    ScenarioOut,
    ScenarioUpdate,
)
from app.services.errors import NotFoundError
from app.services.transaction_service import to_cents


def _life_event_out(event: LifeEvent) -> LifeEventOut:
    return LifeEventOut(
        id=event.id,
        scenario_id=event.scenario_id,
        name=event.name,
        icon=event.icon,
        amount=event.amount_cents / 100,
        event_date=event.event_date,
        is_enabled=event.is_enabled,
    )


def _scenario_out(scenario: ForecastScenario) -> ScenarioOut:
    return ScenarioOut(
        id=scenario.id,
        name=scenario.name,
        monthly_savings=scenario.monthly_savings_cents / 100,
        annual_return_pct=scenario.expected_return_pct,
        inflation_pct=scenario.inflation_pct,
        income_growth_pct=scenario.income_growth_pct,
        horizon_years=scenario.horizon_years,
        include_major_outflows=scenario.include_major_outflows,
        is_baseline=scenario.is_baseline,
        created_at=scenario.created_at,
        life_events=[_life_event_out(event) for event in scenario.life_events],
    )


def _load(db: Session, scenario_id: int) -> ForecastScenario:
    scenario = forecast_repository.get_scenario(db, scenario_id)
    if scenario is None:
        raise NotFoundError("SCENARIO_NOT_FOUND", f"Scenario {scenario_id} not found.")
    return scenario


# --------------------------------------------------------------------------- #
# Scenarios
# --------------------------------------------------------------------------- #
def list_scenarios(db: Session) -> list[ScenarioOut]:
    return [_scenario_out(s) for s in forecast_repository.list_scenarios(db)]


def get_scenario(db: Session, scenario_id: int) -> ScenarioOut:
    return _scenario_out(_load(db, scenario_id))


def create_scenario(db: Session, data: ScenarioIn) -> ScenarioOut:
    scenario = ForecastScenario(
        name=data.name,
        monthly_savings_cents=to_cents(data.monthly_savings),
        expected_return_pct=data.annual_return_pct,
        inflation_pct=data.inflation_pct,
        income_growth_pct=data.income_growth_pct,
        horizon_years=data.horizon_years,
        include_major_outflows=data.include_major_outflows,
        is_baseline=data.is_baseline,
    )
    forecast_repository.add_scenario(db, scenario)
    db.commit()
    db.refresh(scenario)
    return _scenario_out(scenario)


def update_scenario(db: Session, scenario_id: int, data: ScenarioUpdate) -> ScenarioOut:
    scenario = _load(db, scenario_id)
    if data.name is not None:
        scenario.name = data.name
    if data.monthly_savings is not None:
        scenario.monthly_savings_cents = to_cents(data.monthly_savings)
    if data.annual_return_pct is not None:
        scenario.expected_return_pct = data.annual_return_pct
    if data.inflation_pct is not None:
        scenario.inflation_pct = data.inflation_pct
    if data.income_growth_pct is not None:
        scenario.income_growth_pct = data.income_growth_pct
    if data.horizon_years is not None:
        scenario.horizon_years = data.horizon_years
    if data.include_major_outflows is not None:
        scenario.include_major_outflows = data.include_major_outflows
    if data.is_baseline is not None:
        scenario.is_baseline = data.is_baseline
    db.commit()
    db.refresh(scenario)
    return _scenario_out(scenario)


def delete_scenario(db: Session, scenario_id: int) -> None:
    forecast_repository.delete_scenario(db, _load(db, scenario_id))
    db.commit()


# --------------------------------------------------------------------------- #
# Life events
# --------------------------------------------------------------------------- #
def list_life_events(db: Session, scenario_id: int | None = None) -> list[LifeEventOut]:
    return [
        _life_event_out(event)
        for event in forecast_repository.list_life_events(db, scenario_id)
    ]


def create_life_event(db: Session, data: LifeEventIn) -> LifeEventOut:
    _load(db, data.scenario_id)  # 404 before inserting an orphan
    event = LifeEvent(
        scenario_id=data.scenario_id,
        name=data.name,
        icon=data.icon,
        amount_cents=to_cents(data.amount),
        event_date=data.event_date,
        is_enabled=data.is_enabled,
    )
    forecast_repository.add_life_event(db, event)
    db.commit()
    db.refresh(event)
    return _life_event_out(event)


def delete_life_event(db: Session, event_id: int) -> None:
    event = forecast_repository.get_life_event(db, event_id)
    if event is None:
        raise NotFoundError("LIFE_EVENT_NOT_FOUND", f"Life event {event_id} not found.")
    forecast_repository.delete_life_event(db, event)
    db.commit()
