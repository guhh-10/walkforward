from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ForecastScenario, LifeEvent


def list_scenarios(db: Session) -> list[ForecastScenario]:
    """Every saved scenario, oldest first."""
    stmt = select(ForecastScenario).order_by(ForecastScenario.id)
    return list(db.scalars(stmt))


def get_scenario(db: Session, scenario_id: int) -> ForecastScenario | None:
    return db.get(ForecastScenario, scenario_id)


def add_scenario(db: Session, scenario: ForecastScenario) -> ForecastScenario:
    db.add(scenario)
    db.flush()
    return scenario


def delete_scenario(db: Session, scenario: ForecastScenario) -> None:
    db.delete(scenario)
    db.flush()


def list_life_events(db: Session, scenario_id: int | None = None) -> list[LifeEvent]:
    stmt = select(LifeEvent).order_by(LifeEvent.event_date, LifeEvent.id)
    if scenario_id is not None:
        stmt = stmt.where(LifeEvent.scenario_id == scenario_id)
    return list(db.scalars(stmt))


def get_life_event(db: Session, event_id: int) -> LifeEvent | None:
    return db.get(LifeEvent, event_id)


def add_life_event(db: Session, event: LifeEvent) -> LifeEvent:
    db.add(event)
    db.flush()
    return event


def delete_life_event(db: Session, event: LifeEvent) -> None:
    db.delete(event)
    db.flush()
