from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Analysis, Person


def get_or_create_person(session: Session, name: str) -> Person:
    name = name.strip()
    person = session.scalar(select(Person).where(Person.name == name))
    if person is None:
        person = Person(name=name)
        session.add(person)
        session.flush()
    return person


def save_analysis(
    session: Session,
    person: Person,
    source_type: str,
    excerpt: str,
    result: dict,
    occurred_at: datetime | None = None,
) -> Analysis:
    analysis = Analysis(
        person_id=person.id,
        source_type=source_type,
        excerpt=excerpt[:500],
        mood=result["mood"],
        confidence=result["confidence"],
        result=result,
    )
    if occurred_at is not None:
        if occurred_at.tzinfo is not None:
            occurred_at = occurred_at.astimezone(UTC)
        analysis.occurred_at = occurred_at
    session.add(analysis)
    session.flush()
    return analysis


def list_people(session: Session) -> list[Person]:
    return list(session.scalars(select(Person).order_by(Person.name)))


def get_person(session: Session, person_id: int) -> Person | None:
    return session.get(Person, person_id)


def timeline(session: Session, person_id: int) -> list[Analysis]:
    stmt = (
        select(Analysis)
        .where(Analysis.person_id == person_id)
        .order_by(Analysis.occurred_at, Analysis.id)
    )
    return list(session.scalars(stmt))


def get_analysis(session: Session, analysis_id: int) -> Analysis | None:
    return session.get(Analysis, analysis_id)


def delete_person(session: Session, person: Person) -> None:
    session.delete(person)
