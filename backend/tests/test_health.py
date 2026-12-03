from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok(test_settings):
    response = TestClient(create_app(test_settings)).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_docs_are_under_api(test_settings):
    client = TestClient(create_app(test_settings))
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 404
