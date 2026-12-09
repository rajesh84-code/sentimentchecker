"""Thin wrappers around local Hugging Face / faster-whisper models.

Heavy imports happen inside constructors so the API can start (and tests can run)
without torch installed.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

SAMPLE_RATE = 16_000


class TextClassifier(Protocol):
    def classify(self, texts: list[str]) -> list[dict[str, float]]: ...


class SpeechEmotionClassifier(Protocol):
    def classify(self, audio: np.ndarray) -> dict[str, float]: ...


@dataclass
class Transcript:
    text: str
    segments: list[dict]
    language: str | None
    duration: float


class Transcriber(Protocol):
    def transcribe(self, path: str) -> Transcript: ...


class HFTextClassifier:
    def __init__(self, model_name: str, batch_size: int = 16):
        from transformers import pipeline

        self._pipe = pipeline(
            "text-classification", model=model_name, top_k=None, truncation=True, device=-1
        )
        self._batch_size = batch_size

    def classify(self, texts: list[str]) -> list[dict[str, float]]:
        if not texts:
            return []
        outputs = self._pipe(texts, batch_size=self._batch_size)
        return [{o["label"].lower(): float(o["score"]) for o in out} for out in outputs]


class HFSpeechEmotionClassifier:
    """Scores voice tone in ~8s windows and averages them (model was trained on short clips)."""

    def __init__(self, model_name: str, window_s: float = 8.0):
        from transformers import pipeline

        self._pipe = pipeline("audio-classification", model=model_name, top_k=None, device=-1)
        self._window = int(window_s * SAMPLE_RATE)

    def classify(self, audio: np.ndarray) -> dict[str, float]:
        windows = [audio[i : i + self._window] for i in range(0, len(audio), self._window)]
        # Ignore tiny tail windows and near-silent windows; they're mostly noise.
        windows = [w for w in windows if len(w) >= SAMPLE_RATE and np.abs(w).mean() > 1e-3]
        if not windows:
            return {}
        totals: dict[str, float] = {}
        for w in windows:
            for o in self._pipe({"raw": w, "sampling_rate": SAMPLE_RATE}):
                totals[o["label"].lower()] = totals.get(o["label"].lower(), 0.0) + float(o["score"])
        return {k: v / len(windows) for k, v in totals.items()}


class WhisperTranscriber:
    def __init__(self, model_size: str):
        from faster_whisper import WhisperModel

        self._model = WhisperModel(model_size, device="cpu", compute_type="int8")

    def transcribe(self, path: str) -> Transcript:
        segments, info = self._model.transcribe(path, vad_filter=True)
        segs = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]
        return Transcript(
            text=" ".join(s["text"] for s in segs).strip(),
            segments=segs,
            language=info.language,
            duration=info.duration,
        )


def load_audio(path: str) -> np.ndarray:
    """Decode any ffmpeg-supported file to 16 kHz mono float32 (via PyAV, no system ffmpeg)."""
    from faster_whisper import decode_audio

    return decode_audio(path, sampling_rate=SAMPLE_RATE)
