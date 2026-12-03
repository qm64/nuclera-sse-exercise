from pathlib import Path

import pytest

from app.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        alphabet_csv=REPO_ROOT / "data" / "amino-acids.csv",
        allowed_kinds=None,
        serve_frontend=False,
        frontend_dist=tmp_path / "dist",
    )
