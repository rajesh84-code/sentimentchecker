import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.db.models import init_db
from app.explain.explainer import Explainer, build_explainer
from app.models.engine import MoodEngine, build_default_engine

logging.basicConfig(level=logging.INFO)


def create_app(engine: MoodEngine | None = None, explainer: Explainer | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Mood Predictor", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    init_db()
    app.state.engine = engine or build_default_engine(settings)
    app.state.explainer = explainer or build_explainer(settings)
    app.include_router(router)
    return app


app = create_app()
