import os
from os import PathLike
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

from app.alphabet import load_alphabet
from app.api import create_api_router, error_response
from app.body_limit import BodySizeLimitMiddleware
from app.config import API_DOCS_URL, API_OPENAPI_URL, API_PREFIX, MAX_REQUEST_BODY_BYTES, Settings
from app.repository import InMemoryExperimentRepository
from app.validation import Rule, RuleViolation

_HTTP_ERROR_RULES = {
    status.HTTP_404_NOT_FOUND: Rule.NOT_FOUND,
    status.HTTP_405_METHOD_NOT_ALLOWED: Rule.METHOD_NOT_ALLOWED,
}


async def handle_request_shape_error(_request: Request, error: Exception) -> JSONResponse:
    # FastAPI's default 422 body has another shape; the frontend needs one shape.
    assert isinstance(error, RequestValidationError)
    violations = [
        RuleViolation(Rule.REQUEST_SHAPE, f"{'.'.join(map(str, item['loc']))}: {item['msg']}")
        for item in error.errors()
    ]
    return error_response(status.HTTP_422_UNPROCESSABLE_CONTENT, violations)


async def handle_http_error(request: Request, error: Exception) -> Response:
    # API clients read one error shape (design 7.3). Frontend files keep the default response.
    assert isinstance(error, StarletteHTTPException)
    rule = _HTTP_ERROR_RULES.get(error.status_code)
    if rule is None or not request.url.path.startswith(f"{API_PREFIX}/"):
        return await http_exception_handler(request, error)
    response = error_response(error.status_code, [RuleViolation(rule, str(error.detail))])
    # A 405 must keep its Allow header.
    response.headers.update(error.headers or {})
    return response


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(docs_url=API_DOCS_URL, openapi_url=API_OPENAPI_URL, redoc_url=None)
    app.state.settings = settings
    app.state.alphabet = load_alphabet(settings.alphabet_csv, settings.allowed_kinds)
    app.state.repository = InMemoryExperimentRepository(settings.max_experiments)
    app.add_exception_handler(RequestValidationError, handle_request_shape_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)
    app.include_router(create_api_router())
    if settings.serve_frontend:
        _mount_frontend(app, settings.frontend_dist)
    return app


class _FrontendFiles(StaticFiles):
    """Static files with cache headers that let a new release reach the browser."""

    def file_response(
        self, full_path: PathLike[str], stat_result: os.stat_result, scope: Scope, status_code: int = 200
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        if Path(full_path).parent.name == "assets":
            # Vite puts a content hash in each asset name, so a file at one URL never changes.
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            # Without this, a browser can reuse an old index.html, which loads the old bundle.
            response.headers["Cache-Control"] = "no-cache"
        return response


def _mount_frontend(app: FastAPI, frontend_dist: Path) -> None:
    # StaticFiles checks the directory only at the first request; fail at startup instead.
    if not frontend_dist.is_dir():
        raise RuntimeError(f"Frontend build directory does not exist: {frontend_dist}")
    # Mounted after the API router so that /api routes win.
    app.mount("/", _FrontendFiles(directory=frontend_dist, html=True), name="frontend")
