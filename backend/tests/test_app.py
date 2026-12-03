from dataclasses import replace

import pytest
from starlette.testclient import TestClient

from app.alphabet import AlphabetError
from app.main import create_app

LIMIT = 64 * 1024


def test_d7_body_over_limit_returns_413(test_settings):
    client = TestClient(create_app(test_settings))
    response = client.post("/api/validate", content=b"x" * (LIMIT + 1), headers={"content-type": "application/json"})
    assert response.status_code == 413
    assert response.json()["errors"][0]["rule"] == "body_too_large"


def test_d7_chunked_body_over_limit_returns_413(test_settings):
    client = TestClient(create_app(test_settings))
    chunks = (b"x" * 1024 for _ in range(LIMIT // 1024 + 1))
    response = client.post("/api/validate", content=chunks, headers={"content-type": "application/json"})
    assert response.status_code == 413
    assert response.json()["errors"][0]["rule"] == "body_too_large"


def test_d7_body_at_limit_passes_size_check(test_settings):
    client = TestClient(create_app(test_settings))
    response = client.post("/api/validate", content=b"x" * LIMIT, headers={"content-type": "application/json"})
    assert response.status_code == 422


def test_d1_serves_frontend_when_enabled(test_settings, tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<div id='root'></div>")
    client = TestClient(create_app(replace(test_settings, serve_frontend=True, frontend_dist=dist)))
    assert "id='root'" in client.get("/").text
    assert client.get("/api/health").json() == {"status": "ok"}


def test_d1_browser_checks_for_a_new_index_page_and_caches_hashed_assets(test_settings, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<div id='root'></div>")
    (dist / "assets" / "index-abc123.js").write_text("// bundle")
    client = TestClient(create_app(replace(test_settings, serve_frontend=True, frontend_dist=dist)))
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/index.html").headers["cache-control"] == "no-cache"
    assert client.get("/assets/index-abc123.js").headers["cache-control"] == "public, max-age=31536000, immutable"


def test_d1_no_frontend_when_disabled(test_settings):
    assert TestClient(create_app(test_settings)).get("/").status_code == 404


def test_d1_missing_frontend_directory_stops_startup(test_settings, tmp_path):
    with pytest.raises(RuntimeError, match="missing-dist"):
        create_app(replace(test_settings, serve_frontend=True, frontend_dist=tmp_path / "missing-dist"))


def test_d3_bad_allowed_kinds_stops_startup(test_settings):
    with pytest.raises(AlphabetError):
        create_app(replace(test_settings, allowed_kinds=frozenset({"bogus"})))


def test_d3_app_starts_with_environment_settings():
    # In the Docker test stage this uses the image's real paths and environment.
    client = TestClient(create_app())
    assert client.get("/api/health").status_code == 200
