import os

os.environ["MOOD_DATABASE_URL"] = "sqlite://"
os.environ["MOOD_LLM_PROVIDER"] = "none"

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.explain.explainer import Explainer
from app.models.backends import Transcript
from app.models.engine import MoodEngine

KEYWORDS = {
    "joy": ["happy", "great", "love", "thrilled", "awesome"],
    "anger": ["furious", "angry", "unacceptable", "annoyed"],
    "sadness": ["sad", "miss", "lonely", "down"],
    "fear": ["worried", "scared", "anxious"],
}


class FakeEmotion:
    def classify(self, texts):
        out = []
        for t in texts:
            low = t.lower()
            dist = {k: 0.01 for k in ["anger", "disgust", "fear", "joy", "sadness", "surprise"]}
            dist["neutral"] = 0.9
            for label, words in KEYWORDS.items():
                if any(w in low for w in words):
                    dist = {k: 0.02 for k in dist}
                    dist[label] = 0.88
            out.append(dist)
        return out


class FakeSentiment:
    def classify(self, texts):
        out = []
        for t in texts:
            low = t.lower()
            if any(w in low for w in KEYWORDS["joy"]):
                out.append({"negative": 0.05, "neutral": 0.15, "positive": 0.8})
            elif any(w in low for ws in ("anger", "sadness", "fear") for w in KEYWORDS[ws]):
                out.append({"negative": 0.8, "neutral": 0.15, "positive": 0.05})
            else:
                out.append({"negative": 0.1, "neutral": 0.8, "positive": 0.1})
        return out


class FakeSpeech:
    def __init__(self, result=None):
        self.result = result or {"ang": 0.7, "neu": 0.1, "hap": 0.1, "sad": 0.1}

    def classify(self, audio):
        return self.result


class FakeTranscriber:
    def __init__(self, text="I am furious about this delay."):
        self.text = text

    def transcribe(self, path):
        return Transcript(self.text, [{"start": 0.0, "end": 2.0, "text": self.text}], "en", 2.0)


class FakeLLM:
    def __init__(self):
        self.calls = []

    def complete(self, system, user):
        self.calls.append(user)
        return "Comes across as upset."


def make_engine(transcript_text="I am furious about this delay.", audio=True):
    return MoodEngine(
        emotion=FakeEmotion,
        sentiment=FakeSentiment,
        speech=FakeSpeech if audio else None,
        transcriber=(lambda: FakeTranscriber(transcript_text)) if audio else None,
        audio_loader=(lambda path: np.zeros(16000, dtype=np.float32)) if audio else None,
        voice_weight=0.35,
        model_names={"text_emotion": "fake"},
    )


@pytest.fixture
def engine():
    return make_engine()


@pytest.fixture
def client(engine):
    from app.main import create_app

    app = create_app(engine=engine, explainer=Explainer(None))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def llm_client(engine):
    from app.main import create_app

    llm = FakeLLM()
    app = create_app(engine=engine, explainer=Explainer(llm))
    with TestClient(app) as c:
        c.llm = llm
        yield c
