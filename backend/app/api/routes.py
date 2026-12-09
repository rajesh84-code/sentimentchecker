import os
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.schemas import (
    AnalysisOut,
    AnalyzeResponse,
    AnalyzeTextRequest,
    HealthOut,
    PersonOut,
    TimelineOut,
    TimelinePoint,
)
from app.config import get_settings
from app.db import repository as repo
from app.db.models import Analysis, Person, get_session
from app.explain.explainer import Explainer
from app.ingest.chat_parser import looks_like_chat, parse_chat
from app.ingest.email_parser import parse_email
from app.ingest.text import ParsedDocument, parse_plain_text
from app.models.engine import MoodEngine
from app.service import AnalysisError, run_analysis

router = APIRouter(prefix="/api")

AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm", ".mp4", ".aac"}
TEXT_EXTENSIONS = {".txt", ".text", ".log", ".md", ".csv"}


def get_engine(request: Request) -> MoodEngine:
    return request.app.state.engine


def get_explainer(request: Request) -> Explainer:
    return request.app.state.explainer


SessionDep = Annotated[Session, Depends(get_session)]
EngineDep = Annotated[MoodEngine, Depends(get_engine)]
ExplainerDep = Annotated[Explainer, Depends(get_explainer)]


def _analysis_out(a: Analysis) -> AnalysisOut:
    return AnalysisOut(
        id=a.id,
        person_id=a.person_id,
        person_name=a.person.name,
        source_type=a.source_type,
        mood=a.mood,
        mood_label=a.result.get("mood_label", a.mood),
        confidence=a.confidence,
        occurred_at=a.occurred_at,
        created_at=a.created_at,
        excerpt=a.excerpt,
        result=a.result,
    )


def _person_out(p: Person) -> PersonOut:
    latest = max(p.analyses, key=lambda a: (a.occurred_at, a.id), default=None)
    return PersonOut(
        id=p.id,
        name=p.name,
        analysis_count=len(p.analyses),
        latest_mood=latest.mood if latest else None,
        latest_at=latest.occurred_at if latest else None,
    )


def _parse_text(text: str, source_type: str) -> ParsedDocument:
    if source_type == "email":
        return parse_email(text.encode("utf-8"))
    if source_type == "chat" or (source_type == "auto" and looks_like_chat(text)):
        return parse_chat(text)
    return parse_plain_text(text)


def _respond(saved, skipped, doc: ParsedDocument) -> AnalyzeResponse:
    return AnalyzeResponse(
        analyses=[_analysis_out(a) for a in saved], speakers=doc.speakers, skipped=skipped
    )


@router.get("/health", response_model=HealthOut)
def health(engine: EngineDep, explainer: ExplainerDep):
    return HealthOut(
        status="ok",
        audio_enabled=engine.supports_audio,
        llm_enabled=explainer.llm_enabled,
        models=engine.model_names,
    )


@router.post("/analyze/text", response_model=AnalyzeResponse)
def analyze_text(
    body: AnalyzeTextRequest,
    session: SessionDep,
    engine: EngineDep,
    explainer: ExplainerDep,
):
    doc = _parse_text(body.text, body.source_type)
    try:
        saved, skipped = run_analysis(
            session, engine, explainer, doc, body.person, body.speaker, body.use_llm
        )
    except AnalysisError as e:
        raise HTTPException(422, str(e)) from None
    return _respond(saved, skipped, doc)


@router.post("/analyze/file", response_model=AnalyzeResponse)
def analyze_file(
    file: Annotated[UploadFile, File()],
    session: SessionDep,
    engine: EngineDep,
    explainer: ExplainerDep,
    person: Annotated[str | None, Form()] = None,
    speaker: Annotated[str | None, Form()] = None,
    use_llm: Annotated[bool, Form()] = True,
):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    raw = file.file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(413, f"File is larger than {get_settings().max_upload_mb} MB.")
    if not raw:
        raise HTTPException(422, "The uploaded file is empty.")

    ext = Path(file.filename or "").suffix.lower()
    content_type = (file.content_type or "").lower()
    precomputed = None

    try:
        if ext in AUDIO_EXTENSIONS or content_type.startswith("audio/"):
            doc, precomputed = _analyze_audio(raw, ext or ".wav", engine)
        elif ext == ".eml" or content_type == "message/rfc822":
            doc = parse_email(raw)
        elif ext in TEXT_EXTENSIONS or content_type.startswith("text/") or not ext:
            doc = _parse_text(raw.decode("utf-8-sig", errors="replace"), "auto")
        else:
            raise AnalysisError(f"Unsupported file type '{ext}'. Use .txt, .eml or audio files.")

        saved, skipped = run_analysis(
            session, engine, explainer, doc, person, speaker, use_llm, precomputed=precomputed
        )
    except AnalysisError as e:
        raise HTTPException(422, str(e)) from None
    return _respond(saved, skipped, doc)


def _analyze_audio(raw: bytes, ext: str, engine: MoodEngine) -> tuple[ParsedDocument, dict]:
    if not engine.supports_audio:
        raise AnalysisError("Audio analysis is not enabled on this server.")
    fd, path = tempfile.mkstemp(suffix=ext)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        try:
            transcript, result = engine.analyze_audio(path)
        except ValueError as e:
            raise AnalysisError(str(e)) from None
        except Exception as e:  # noqa: BLE001 - undecodable/corrupt audio surfaces as various decoder errors
            raise AnalysisError(f"Could not process this audio file: {e}") from None
    finally:
        os.unlink(path)
    doc = parse_plain_text(transcript.text)
    doc.source_type = "audio"
    return doc, result


@router.get("/people", response_model=list[PersonOut])
def people(session: SessionDep):
    return [_person_out(p) for p in repo.list_people(session)]


def _require_person(session: Session, person_id: int) -> Person:
    person = repo.get_person(session, person_id)
    if person is None:
        raise HTTPException(404, "Person not found.")
    return person


@router.get("/people/{person_id}/timeline", response_model=TimelineOut)
def person_timeline(person_id: int, session: SessionDep):
    person = _require_person(session, person_id)
    points = [
        TimelinePoint(
            id=a.id,
            occurred_at=a.occurred_at,
            source_type=a.source_type,
            mood=a.mood,
            mood_label=a.result.get("mood_label", a.mood),
            confidence=a.confidence,
            valence=a.result.get("valence", 0.0),
            emotions=a.result.get("emotions", {}),
            excerpt=a.excerpt,
        )
        for a in repo.timeline(session, person_id)
    ]
    return TimelineOut(person=_person_out(person), points=points)


@router.delete("/people/{person_id}", status_code=204)
def delete_person(person_id: int, session: SessionDep):
    repo.delete_person(session, _require_person(session, person_id))
    session.commit()


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut)
def analysis(analysis_id: int, session: SessionDep):
    a = repo.get_analysis(session, analysis_id)
    if a is None:
        raise HTTPException(404, "Analysis not found.")
    return _analysis_out(a)
