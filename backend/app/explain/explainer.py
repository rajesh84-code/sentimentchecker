import logging
from typing import Protocol

from app.config import Settings
from app.explain.redact import redact
from app.fusion.scoring import MOOD_LABELS

log = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You explain the output of an emotion-detection model to a non-technical user. "
    "In 2-3 short sentences, say what mood the writing/speech suggests and point to the tone "
    "cues (word choice, phrasing, intensity) behind it. Use hedged language ('suggests', "
    "'comes across as'). Never diagnose mental health conditions or give medical advice. "
    "Personal details have been replaced with placeholders like [PERSON]; do not guess them."
)


def template_explanation(result: dict, source_type: str) -> str:
    mood = result["mood"]
    pct = round(result["confidence"] * 100)
    parts = [f"The {source_type} comes across as {MOOD_LABELS[mood].lower()} ({pct}% confidence)."]

    ranked = sorted(result["emotions"].items(), key=lambda kv: kv[1], reverse=True)
    runner_up = next(((k, v) for k, v in ranked if k != mood and v >= 0.15), None)
    if runner_up:
        parts.append(f"There are also signs of {MOOD_LABELS[runner_up[0]].lower()}.")

    v = result["valence"]
    tone = "positive" if v > 0.2 else "negative" if v < -0.2 else "fairly neutral"
    parts.append(f"Overall sentiment is {tone}.")

    if result.get("voice_emotions"):
        parts.append(
            "Voice tone matches the words."
            if result.get("voice_agrees")
            else "Voice tone differs from the words, so the mood may be mixed."
        )
    if result["highlights"]:
        parts.append(f'Strongest cue: "{result["highlights"][0]["text"][:160]}"')
    return " ".join(parts)


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class OpenAIClient:
    def __init__(self, settings: Settings):
        from openai import AzureOpenAI, OpenAI

        if settings.llm_provider == "azure":
            self._client = AzureOpenAI(
                api_key=settings.azure_openai_api_key,
                azure_endpoint=settings.azure_openai_endpoint,
                api_version=settings.azure_openai_api_version,
            )
            self._model = settings.azure_openai_deployment
        else:
            self._client = OpenAI(api_key=settings.openai_api_key)
            self._model = settings.openai_model

    def complete(self, system: str, user: str) -> str:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.3,
            max_tokens=200,
        )
        return (resp.choices[0].message.content or "").strip()


class Explainer:
    def __init__(self, llm: LLMClient | None = None):
        self._llm = llm

    @property
    def llm_enabled(self) -> bool:
        return self._llm is not None

    def explain(
        self, result: dict, source_type: str, text: str, names: list[str], use_llm: bool = True
    ) -> dict:
        fallback = {"source": "template", "text": template_explanation(result, source_type)}
        if not (use_llm and self._llm):
            return fallback

        top_emotions = ", ".join(
            f"{k} {round(v * 100)}%"
            for k, v in sorted(result["emotions"].items(), key=lambda kv: kv[1], reverse=True)[:3]
        )
        user = (
            f"Source: {source_type}\n"
            f"Detected mood: {result['mood_label']} ({round(result['confidence'] * 100)}%)\n"
            f"Top emotions: {top_emotions}\n"
            f"Sentiment valence (-1..1): {result['valence']}\n"
            + (f"Voice tone: {result['voice_emotions']}\n" if result.get("voice_emotions") else "")
            + f"\nText (redacted, may be truncated):\n{redact(text, names)[:3000]}"
        )
        try:
            answer = self._llm.complete(_SYSTEM_PROMPT, user)
        except Exception:  # network/auth/quota errors must not break analysis
            log.exception("LLM explanation failed; using template")
            return fallback
        return {"source": "llm", "text": answer} if answer else fallback


def build_explainer(settings: Settings) -> Explainer:
    provider = settings.llm_provider.lower()
    if provider not in ("openai", "azure"):
        return Explainer(None)
    try:
        return Explainer(OpenAIClient(settings))
    except Exception:
        log.exception("Could not initialise LLM provider %s; explanations use templates", provider)
        return Explainer(None)
