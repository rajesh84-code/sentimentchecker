import pytest

from app.explain.explainer import template_explanation
from app.explain.redact import redact
from app.fusion import scoring


def dist(**kw):
    base = {k: 0.0 for k in scoring.EMOTIONS}
    base.update(kw)
    return base


def test_fuse_without_voice_is_text():
    text = dist(joy=0.8, neutral=0.2)
    assert scoring.fuse(text, None, 0.5) == pytest.approx(text)


def test_fuse_blends_and_keeps_text_only_labels():
    text = dist(fear=0.5, neutral=0.5)
    voice = {"neutral": 0.0, "joy": 0.0, "anger": 1.0, "sadness": 0.0}
    fused = scoring.fuse(text, voice, 0.5)
    assert sum(fused.values()) == pytest.approx(1.0)
    assert fused["anger"] > 0.3
    assert fused["fear"] > fused["neutral"]  # fear isn't a voice label, so keeps text weight


def test_map_voice_labels():
    assert scoring.map_voice({"neu": 0.4, "hap": 0.6}) == {"neutral": 0.4, "joy": 0.6}


def test_pick_mood_prefers_close_emotion_over_neutral():
    assert scoring.pick_mood(dist(neutral=0.45, sadness=0.42, joy=0.13))[0] == "sadness"
    assert scoring.pick_mood(dist(neutral=0.7, sadness=0.2, joy=0.1))[0] == "neutral"


def test_build_result_shape():
    chunks = ["I love this.", "The meeting is at 3."]
    emotions = [dist(joy=0.9, neutral=0.1), dist(neutral=1.0)]
    sentiments = [
        {"negative": 0.0, "neutral": 0.1, "positive": 0.9},
        {"negative": 0.1, "neutral": 0.8, "positive": 0.1},
    ]
    result = scoring.build_result(chunks, emotions, sentiments)
    assert result["mood"] in ("joy", "neutral")
    assert result["valence"] > 0
    assert result["highlights"][0]["text"] == "I love this."
    assert len(result["segments"]) == 2
    assert result["voice_emotions"] is None
    assert sum(result["emotions"].values()) == pytest.approx(1.0, abs=1e-3)


def test_empty_distribution_defaults_to_neutral():
    assert scoring.weighted_average([], [], scoring.EMOTIONS)["neutral"] == 1.0


def test_redact():
    text = "Mail jane.doe@acme.com or call +1 (555) 123-4567. Jane Doe said hi; see https://x.io/a"
    out = redact(text, ["Jane Doe"])
    assert "acme" not in out and "555" not in out and "x.io" not in out
    assert "Jane" not in out and "Doe" not in out
    assert "[EMAIL]" in out and "[PHONE]" in out and "[PERSON]" in out


def test_template_explanation_mentions_mood():
    result = scoring.build_result(
        ["I'm so angry."],
        [dist(anger=0.9, neutral=0.1)],
        [{"negative": 0.9, "neutral": 0.1, "positive": 0.0}],
    )
    text = template_explanation(result, "email")
    assert "angry" in text.lower() and "negative" in text
