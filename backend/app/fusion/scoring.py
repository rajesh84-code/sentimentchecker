"""Pure scoring logic: turn per-chunk model outputs into one mood result.

Kept free of ML imports so it can be unit-tested without downloading models.
"""

EMOTIONS = ["anger", "disgust", "fear", "joy", "neutral", "sadness", "surprise"]

MOOD_LABELS = {
    "anger": "Angry / Frustrated",
    "disgust": "Disgusted",
    "fear": "Anxious / Worried",
    "joy": "Happy / Positive",
    "neutral": "Calm / Neutral",
    "sadness": "Sad / Down",
    "surprise": "Surprised",
}

# superb/wav2vec2-base-superb-er only knows 4 classes.
VOICE_LABEL_MAP = {"neu": "neutral", "hap": "joy", "ang": "anger", "sad": "sadness"}

SENTIMENTS = ["negative", "neutral", "positive"]


def _normalize(dist: dict[str, float], keys: list[str]) -> dict[str, float]:
    total = sum(max(dist.get(k, 0.0), 0.0) for k in keys)
    if total <= 0:
        return {k: (1.0 if k == "neutral" else 0.0) for k in keys}
    return {k: max(dist.get(k, 0.0), 0.0) / total for k in keys}


def weighted_average(dists: list[dict[str, float]], weights: list[float], keys: list[str]) -> dict:
    if not dists:
        return _normalize({}, keys)
    total_w = sum(weights) or 1.0
    avg = {k: sum(d.get(k, 0.0) * w for d, w in zip(dists, weights)) / total_w for k in keys}
    return _normalize(avg, keys)


def chunk_weights(chunks: list[str]) -> list[float]:
    # Longer sentences carry more signal, but cap so one wall of text can't dominate.
    return [min(len(c), 300) / 300 + 0.25 for c in chunks]


def map_voice(raw: dict[str, float]) -> dict[str, float]:
    mapped: dict[str, float] = {}
    for label, score in raw.items():
        key = VOICE_LABEL_MAP.get(label.lower(), label.lower())
        if key in EMOTIONS:
            mapped[key] = mapped.get(key, 0.0) + score
    return mapped


def fuse(text: dict[str, float], voice: dict[str, float] | None, voice_weight: float) -> dict:
    """Blend text and voice emotion distributions.

    Voice only covers some emotions, so for labels it can't express the text score is kept
    as-is; the result is renormalized.
    """
    if not voice or voice_weight <= 0:
        return _normalize(text, EMOTIONS)
    w = min(max(voice_weight, 0.0), 1.0)
    blended = {
        k: ((1 - w) * text.get(k, 0.0) + w * voice[k]) if k in voice else text.get(k, 0.0)
        for k in EMOTIONS
    }
    return _normalize(blended, EMOTIONS)


def valence(sentiment: dict[str, float]) -> float:
    return round(sentiment.get("positive", 0.0) - sentiment.get("negative", 0.0), 4)


def top(dist: dict[str, float]) -> tuple[str, float]:
    label = max(dist, key=dist.get)
    return label, dist[label]


def pick_mood(emotions: dict[str, float], min_margin: float = 0.05) -> tuple[str, float]:
    """Top emotion, but don't call it 'neutral' when a real emotion is nearly as strong.

    Averaging many mostly-neutral sentences tends to bury a clear emotional signal.
    """
    label, score = top(emotions)
    if label == "neutral":
        others = {k: v for k, v in emotions.items() if k != "neutral"}
        alt, alt_score = top(others)
        if alt_score >= score - min_margin:
            return alt, alt_score
    return label, score


def highlights(
    chunks: list[str], chunk_emotions: list[dict[str, float]], mood: str, limit: int = 3
) -> list[dict]:
    """Sentences that most strongly express the detected mood (or any emotion if neutral)."""
    scored = []
    for text, dist in zip(chunks, chunk_emotions):
        if mood == "neutral":
            label, score = top({k: v for k, v in dist.items() if k != "neutral"})
        else:
            label, score = mood, dist.get(mood, 0.0)
        scored.append({"text": text, "emotion": label, "score": round(score, 4)})
    scored.sort(key=lambda s: s["score"], reverse=True)
    return [s for s in scored[:limit] if s["score"] >= 0.2]


def build_result(
    chunks: list[str],
    chunk_emotions: list[dict[str, float]],
    chunk_sentiments: list[dict[str, float]],
    voice_raw: dict[str, float] | None = None,
    voice_weight: float = 0.0,
    max_segments: int = 200,
) -> dict:
    weights = chunk_weights(chunks)
    text_emotions = weighted_average(chunk_emotions, weights, EMOTIONS)
    sentiment = weighted_average(chunk_sentiments, weights, SENTIMENTS)
    voice = _normalize(map_voice(voice_raw), list(VOICE_LABEL_MAP.values())) if voice_raw else None
    emotions = fuse(text_emotions, voice, voice_weight if voice else 0.0)
    mood, confidence = pick_mood(emotions)

    segments = []
    for text, emo, sent in list(zip(chunks, chunk_emotions, chunk_sentiments))[:max_segments]:
        label, score = top(emo)
        segments.append(
            {"text": text, "emotion": label, "score": round(score, 4), "valence": valence(sent)}
        )

    return {
        "mood": mood,
        "mood_label": MOOD_LABELS[mood],
        "confidence": round(confidence, 4),
        "emotions": _round(emotions),
        "text_emotions": _round(text_emotions),
        "voice_emotions": _round(voice) if voice else None,
        "voice_weight": voice_weight if voice else 0.0,
        "voice_agrees": (top(voice)[0] == top(text_emotions)[0]) if voice else None,
        "sentiment": _round(sentiment),
        "valence": valence(sentiment),
        "highlights": highlights(chunks, chunk_emotions, mood),
        "segments": segments,
    }


def _round(d: dict[str, float]) -> dict[str, float]:
    return {k: round(v, 4) for k, v in d.items()}
