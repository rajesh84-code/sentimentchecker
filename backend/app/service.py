"""Orchestrates: parsed document -> per-person mood results -> saved analyses."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db import repository as repo
from app.db.models import Analysis
from app.explain.explainer import Explainer
from app.ingest.text import ParsedDocument
from app.models.engine import MoodEngine


class AnalysisError(ValueError):
    """User-facing problem with the input (bad speaker, no text, ...)."""


@dataclass
class Target:
    person_name: str
    text: str
    speaker: str | None
    occurred_at: object = None


def _targets(doc: ParsedDocument, person: str | None, speaker: str | None) -> list[Target]:
    person = (person or "").strip() or None

    if doc.source_type == "chat":
        speakers = doc.speakers
        if not speakers:
            raise AnalysisError("Could not find any 'Name: message' lines in this chat.")
        if speaker:
            if speaker not in speakers:
                raise AnalysisError(f"Speaker '{speaker}' not found. Found: {', '.join(speakers)}")
            chosen = [speaker]
        else:
            chosen = speakers
        # A custom person name only makes sense when a single speaker is analyzed.
        return [
            Target(
                person_name=(person if person and len(chosen) == 1 else s),
                text=doc.text_for(s),
                speaker=s,
                occurred_at=doc.latest_timestamp(s),
            )
            for s in chosen
        ]

    if doc.source_type == "email":
        msg = doc.messages[0]
        name = person or msg.speaker
        if not name:
            raise AnalysisError("Couldn't find the sender in this email; please enter a person.")
        return [Target(name, msg.text, msg.speaker, msg.timestamp)]

    if not person:
        raise AnalysisError("Please enter whose mood this is (person name).")
    return [Target(person, doc.text_for(), None, doc.latest_timestamp())]


def run_analysis(
    session: Session,
    engine: MoodEngine,
    explainer: Explainer,
    doc: ParsedDocument,
    person: str | None,
    speaker: str | None,
    use_llm: bool,
    precomputed: dict | None = None,
) -> tuple[list[Analysis], list[str]]:
    """Analyze each target person; returns (saved analyses, skipped speaker names)."""
    targets = _targets(doc, person, speaker)
    known_names = [t.person_name for t in targets] + doc.speakers

    saved, skipped = [], []
    for t in targets:
        try:
            result = precomputed if precomputed is not None else engine.analyze_text(t.text)
        except ValueError:
            if len(targets) == 1:
                raise AnalysisError("No analyzable text found.") from None
            skipped.append(t.speaker or t.person_name)
            continue

        result = dict(result)
        result["explanation"] = explainer.explain(
            result, doc.source_type, t.text, known_names, use_llm=use_llm
        )
        if doc.metadata:
            result["metadata"] = doc.metadata

        person_row = repo.get_or_create_person(session, t.person_name)
        saved.append(
            repo.save_analysis(
                session, person_row, doc.source_type, t.text, result, occurred_at=t.occurred_at
            )
        )

    session.commit()
    return saved, skipped
