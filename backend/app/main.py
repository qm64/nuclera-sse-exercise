from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.alphabet import load_alphabet
from app.api import create_api_router, error_response
from app.body_limit import BodySizeLimitMiddleware
from app.config import API_DOCS_URL, API_OPENAPI_URL, MAX_REQUEST_BODY_BYTES, Settings
from app.repository import InMemoryExperimentRepository
from app.validation import Rule, RuleViolation


async def handle_request_shape_error(_request: Request, error: Exception) -> JSONResponse:
    # FastAPI's default 422 body has another shape; the frontend needs one shape.
    assert isinstance(error, RequestValidationError)
    violations = [
        RuleViolation(Rule.REQUEST_SHAPE, f"{'.'.join(map(str, item['loc']))}: {item['msg']}")
        for item in error.errors()
    ]
    return error_response(status.HTTP_422_UNPROCESSABLE_CONTENT, violations)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(docs_url=API_DOCS_URL, openapi_url=API_OPENAPI_URL, redoc_url=None)
    app.state.settings = settings
    app.state.alphabet = load_alphabet(settings.alphabet_csv, settings.allowed_kinds)
    app.state.repository = InMemoryExperimentRepository(settings.max_experiments)
    app.add_exception_handler(RequestValidationError, handle_request_shape_error)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)
    app.include_router(create_api_router())
    if settings.serve_frontend:
        _mount_frontend(app, settings.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, frontend_dist: Path) -> None:
    # StaticFiles checks the directory only at the first request; fail at startup instead.
    if not frontend_dist.is_dir():
        raise RuntimeError(f"Frontend build directory does not exist: {frontend_dist}")
    # Mounted after the API router so that /api routes win.
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
