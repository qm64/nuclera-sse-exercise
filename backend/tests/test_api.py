import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import MAX_REQUEST_BODY_BYTES
from app.main import create_app
from tests.sequence_sets import ACCEPT_SET, REJECT_SET


@pytest.fixture
def client(test_settings):
    return TestClient(create_app(test_settings))


def create(client, name="Screen 1", sequences=ACCEPT_SET):
    return client.post("/api/experiments", json={"name": name, "sequences": sequences})


def test_r3_create_returns_201_with_detail(client):
    response = create(client)
    body = response.json()
    assert response.status_code == 201
    assert body["id"] == "EXP-0001" and body["name"] == "Screen 1"
    assert body["sequence_count"] == 20 and body["sequences"] == ACCEPT_SET
    assert body["analysis"]["valid"] is True and body["analysis"]["prefix"] == "ACDEFGH"
    assert body["created_at"].endswith(("Z", "+00:00"))


def test_r4_invalid_set_returns_422_with_all_errors(client):
    response = create(client, sequences=REJECT_SET)
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert {e["rule"] for e in errors} == {"prefix_too_short", "middle_length"}
    assert "sequence_numbers" not in next(e for e in errors if e["rule"] == "prefix_too_short")


def test_d6_duplicate_name_returns_409_naming_existing(client):
    create(client)
    response = create(client, name=" screen 1 ")
    assert response.status_code == 409
    [error] = response.json()["errors"]
    assert error["rule"] == "duplicate_name"
    assert error["details"]["existing"]["id"] == "EXP-0001"
    assert "EXP-0001" in error["message"] and "'Screen 1'" in error["message"]


def test_d6_content_errors_come_before_duplicate(client):
    create(client)
    response = create(client, sequences=REJECT_SET)
    assert response.status_code == 422
    assert "duplicate_name" not in {e["rule"] for e in response.json()["errors"]}


def test_d6_name_errors_return_422(client):
    assert create(client, name="   ").json()["errors"][0]["rule"] == "name_empty"


def test_d7_store_full_returns_409(test_settings):
    client = TestClient(create_app(replace(test_settings, max_experiments=1)))
    create(client, name="A")
    response = create(client, name="B")
    assert response.status_code == 409 and response.json()["errors"][0]["rule"] == "store_full"


def test_r5_list_returns_summaries_newest_first(client):
    create(client, name="A")
    create(client, name="B")
    items = client.get("/api/experiments").json()
    assert [i["id"] for i in items] == ["EXP-0002", "EXP-0001"]
    assert set(items[0]) == {"id", "name", "created_at", "sequence_count"}


def test_r6_detail_and_not_found(client):
    create(client)
    assert client.get("/api/experiments/EXP-0001").json()["sequences"] == ACCEPT_SET
    response = client.get("/api/experiments/EXP-0099")
    assert response.status_code == 404 and response.json()["errors"][0]["rule"] == "not_found"


def test_d4_validate_stores_nothing(client):
    response = client.post("/api/validate", json={"sequences": ACCEPT_SET})
    assert response.status_code == 200 and response.json()["valid"] is True
    assert client.get("/api/experiments").json() == []


def test_d4_validate_gives_analysis_for_partial_input(client):
    body = client.post("/api/validate", json={"sequences": ACCEPT_SET[:5]}).json()
    assert body["valid"] is False and body["prefix"] == "ACDEFGH"
    assert "sequence_count" in {e["rule"] for e in body["errors"]}


def test_d4_request_shape_errors_use_error_shape(client):
    response = client.post("/api/validate", json={"sequences": "ACDEF"})
    assert response.status_code == 422 and response.json()["errors"][0]["rule"] == "request_shape"


def test_d7_many_short_sequences_are_rejected_by_count(client):
    response = create(client, sequences=["A"] * 1000)
    assert response.status_code == 422
    assert "sequence_count" in {e["rule"] for e in response.json()["errors"]}


@pytest.mark.parametrize("sequences", [["!"] * 12000, [""] * 16000, ["A A"] * 9000])
def test_d7_response_is_not_larger_than_the_request_limit(client, sequences):
    # Without a bound, a 64 KB request gave a response of several MB.
    response = client.post("/api/validate", json={"sequences": sequences})
    assert response.status_code == 200
    assert len(response.content) < MAX_REQUEST_BODY_BYTES


def test_d6_name_is_stored_as_text(client):
    assert create(client, name="<b>x</b>").json()["name"] == "<b>x</b>"


def test_d4_validate_leaves_out_absent_error_fields(client):
    errors = client.post("/api/validate", json={"sequences": REJECT_SET}).json()["errors"]
    prefix_error = next(e for e in errors if e["rule"] == "prefix_too_short")
    assert "sequence_numbers" not in prefix_error
    assert all(value is not None for e in errors for value in e.values())


LONE_SURROGATE = "\ud800"


def post_raw(client, path, payload):
    # json.dumps escapes the surrogate as text; the test client cannot encode it itself.
    return client.post(
        path, content=json.dumps(payload), headers={"Content-Type": "application/json"}
    )


def test_d4_lone_surrogate_in_name_is_422_and_list_still_works(client):
    response = post_raw(
        client, "/api/experiments", {"name": "x" + LONE_SURROGATE, "sequences": ACCEPT_SET}
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["rule"] == "request_shape"
    assert client.get("/api/experiments").status_code == 200


@pytest.mark.parametrize("path", ["/api/validate", "/api/experiments"])
def test_d4_lone_surrogate_in_sequence_is_422(client, path):
    sequences = [LONE_SURROGATE + "AAAA", *ACCEPT_SET[1:]]
    response = post_raw(client, path, {"name": "n", "sequences": sequences})
    assert response.status_code == 422
    assert response.json()["errors"][0]["rule"] == "request_shape"
    assert client.get("/api/experiments").status_code == 200


def test_openapi_documents_error_bodies(client):
    paths = client.get("/api/openapi.json").json()["paths"]
    error_ref = "#/components/schemas/ErrorBodyModel"

    def schema_ref(path, method, code):
        return paths[path][method]["responses"][code]["content"]["application/json"]["schema"]["$ref"]

    for path, method, codes in (
        ("/api/validate", "post", ("413", "422")),
        ("/api/experiments", "post", ("413", "422")),
        ("/api/experiments/{experiment_id}", "get", ("422",)),
    ):
        for code in codes:
            assert schema_ref(path, method, code) == error_ref


@pytest.mark.parametrize("method, path, status, rule", [
    ("get", "/api/no-such-route", 404, "not_found"),
    ("post", "/api/health", 405, "method_not_allowed"),
    ("delete", "/api/experiments", 405, "method_not_allowed"),
])
def test_d4_framework_errors_under_api_use_error_shape(client, method, path, status, rule):
    response = client.request(method, path)
    assert response.status_code == status
    assert [e["rule"] for e in response.json()["errors"]] == [rule]
