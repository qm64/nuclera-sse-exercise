from fastapi import FastAPI

from app.api import create_api_router
from app.config import API_DOCS_URL, API_OPENAPI_URL, Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(docs_url=API_DOCS_URL, openapi_url=API_OPENAPI_URL, redoc_url=None)
    app.state.settings = settings
    app.include_router(create_api_router())
    return app
