"""Runs the real Hugging Face models. Slow; downloads ~1 GB on first run.

Run with: uv run pytest -m slow
"""

import pytest

from app.config import Settings
from app.models.engine import build_default_engine


@pytest.mark.slow
def test_real_text_models():
    engine = build_default_engine(Settings())
    happy = engine.analyze_text("I just got the job offer! I'm so excited and grateful.")
    angry = engine.analyze_text("This is the third time you've ignored my request. Unacceptable.")
    assert happy["mood"] == "joy" and happy["valence"] > 0.3
    assert angry["mood"] in ("anger", "disgust") and angry["valence"] < -0.3
