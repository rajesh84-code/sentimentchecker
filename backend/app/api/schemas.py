from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AnalyzeTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    person: str | None = Field(default=None, max_length=200)
    source_type: Literal["auto", "text", "chat", "email"] = "auto"
    speaker: str | None = None
    use_llm: bool = True


class AnalysisOut(BaseModel):
    id: int
    person_id: int
    person_name: str
    source_type: str
    mood: str
    mood_label: str
    confidence: float
    occurred_at: datetime
    created_at: datetime
    excerpt: str
    result: dict


class AnalyzeResponse(BaseModel):
    analyses: list[AnalysisOut]
    speakers: list[str] = []
    skipped: list[str] = []


class PersonOut(BaseModel):
    id: int
    name: str
    analysis_count: int
    latest_mood: str | None
    latest_at: datetime | None


class TimelinePoint(BaseModel):
    id: int
    occurred_at: datetime
    source_type: str
    mood: str
    mood_label: str
    confidence: float
    valence: float
    emotions: dict[str, float]
    excerpt: str


class TimelineOut(BaseModel):
    person: PersonOut
    points: list[TimelinePoint]


class HealthOut(BaseModel):
    status: str
    audio_enabled: bool
    llm_enabled: bool
    models: dict
