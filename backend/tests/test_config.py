import pytest

from app.config import Settings
from tests.conftest import REPO_ROOT


def test_settings_defaults_point_into_repo():
    settings = Settings.from_env({})
    assert settings.alphabet_csv == REPO_ROOT / "data" / "amino-acids.csv"
    assert settings.allowed_kinds is None
    assert settings.serve_frontend is False
    assert settings.frontend_dist == REPO_ROOT / "frontend" / "dist"
    assert settings.max_experiments == 1000


def test_d3_allowed_kinds_are_split_and_trimmed():
    settings = Settings.from_env({"ALLOWED_KINDS": "standard, ambiguity"})
    assert settings.allowed_kinds == frozenset({"standard", "ambiguity"})


def test_d3_empty_allowed_kinds_means_all():
    assert Settings.from_env({"ALLOWED_KINDS": " "}).allowed_kinds is None


@pytest.mark.parametrize("value, expected", [("true", True), ("TRUE", True), ("false", False)])
def test_d1_serve_frontend_values(value, expected):
    assert Settings.from_env({"SERVE_FRONTEND": value}).serve_frontend is expected


def test_d1_serve_frontend_rejects_other_values():
    with pytest.raises(ValueError, match="SERVE_FRONTEND"):
        Settings.from_env({"SERVE_FRONTEND": "yes"})
