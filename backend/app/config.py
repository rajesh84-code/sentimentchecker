from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="MOOD_", extra="ignore")

    database_url: str = "sqlite:///./mood.db"
    cors_origins: list[str] = ["http://localhost:5173"]

    text_emotion_model: str = "j-hartmann/emotion-english-distilroberta-base"
    sentiment_model: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
    speech_emotion_model: str = "superb/wav2vec2-base-superb-er"
    whisper_model: str = "small"

    # Share of the final score given to voice tone when audio is analyzed.
    voice_weight: float = 0.35

    # Optional LLM explainer: "none", "openai" or "azure".
    llm_provider: str = "none"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_deployment: str | None = None
    azure_openai_api_version: str = "2024-06-01"

    max_upload_mb: int = 25


@lru_cache
def get_settings() -> Settings:
    return Settings()
