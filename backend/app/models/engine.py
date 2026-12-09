import threading
from collections.abc import Callable

import numpy as np

from app.config import Settings
from app.fusion.scoring import build_result
from app.ingest.text import split_sentences
from app.models.backends import (
    SpeechEmotionClassifier,
    TextClassifier,
    Transcriber,
    Transcript,
)


class _Lazy:
    """Load a model on first use, once, even under concurrent requests."""

    def __init__(self, factory: Callable):
        self._factory = factory
        self._value = None
        self._lock = threading.Lock()

    def get(self):
        if self._value is None:
            with self._lock:
                if self._value is None:
                    self._value = self._factory()
        return self._value


class MoodEngine:
    def __init__(
        self,
        emotion: Callable[[], TextClassifier],
        sentiment: Callable[[], TextClassifier],
        speech: Callable[[], SpeechEmotionClassifier] | None = None,
        transcriber: Callable[[], Transcriber] | None = None,
        audio_loader: Callable[[str], np.ndarray] | None = None,
        voice_weight: float = 0.35,
        model_names: dict | None = None,
    ):
        self._emotion = _Lazy(emotion)
        self._sentiment = _Lazy(sentiment)
        self._speech = _Lazy(speech) if speech else None
        self._transcriber = _Lazy(transcriber) if transcriber else None
        self._audio_loader = audio_loader
        self.voice_weight = voice_weight
        self.model_names = model_names or {}

    @property
    def supports_audio(self) -> bool:
        return self._transcriber is not None

    def analyze_text(self, text: str, voice_raw: dict[str, float] | None = None) -> dict:
        chunks = split_sentences(text)
        if not chunks:
            raise ValueError("No analyzable text found.")
        emotions = self._emotion.get().classify(chunks)
        sentiments = self._sentiment.get().classify(chunks)
        result = build_result(
            chunks, emotions, sentiments, voice_raw=voice_raw, voice_weight=self.voice_weight
        )
        result["models"] = self.model_names
        return result

    def analyze_audio(self, path: str) -> tuple[Transcript, dict]:
        if not self._transcriber:
            raise RuntimeError("Audio analysis is not enabled.")
        transcript = self._transcriber.get().transcribe(path)

        voice_raw = None
        if self._speech and self._audio_loader:
            voice_raw = self._speech.get().classify(self._audio_loader(path)) or None

        if not transcript.text:
            raise ValueError("No speech detected in the recording.")
        result = self.analyze_text(transcript.text, voice_raw=voice_raw)
        result["transcript"] = {
            "language": transcript.language,
            "duration": round(transcript.duration, 2),
            "segments": transcript.segments,
        }
        return transcript, result


def build_default_engine(settings: Settings) -> MoodEngine:
    from app.models.backends import (
        HFSpeechEmotionClassifier,
        HFTextClassifier,
        WhisperTranscriber,
        load_audio,
    )

    return MoodEngine(
        emotion=lambda: HFTextClassifier(settings.text_emotion_model),
        sentiment=lambda: HFTextClassifier(settings.sentiment_model),
        speech=lambda: HFSpeechEmotionClassifier(settings.speech_emotion_model),
        transcriber=lambda: WhisperTranscriber(settings.whisper_model),
        audio_loader=load_audio,
        voice_weight=settings.voice_weight,
        model_names={
            "text_emotion": settings.text_emotion_model,
            "sentiment": settings.sentiment_model,
            "speech_emotion": settings.speech_emotion_model,
            "transcription": f"faster-whisper/{settings.whisper_model}",
        },
    )
