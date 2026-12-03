import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

REQUIRED_SEQUENCE_COUNT = 20
MIN_PREFIX_LENGTH = 5
MIN_POSTFIX_LENGTH = 5
MIN_MIDDLE_LENGTH = 2
MAX_MIDDLE_LENGTH = 9
MAX_SEQUENCE_LENGTH = 2000
MAX_NAME_LENGTH = 100
MAX_REQUEST_BODY_BYTES = 64 * 1024
MAX_EXPERIMENTS = 1000
# These two bound the response size. One 64 KB request can hold about 64,000
# bad characters, or about 16,000 sequences that each give an error.
MAX_REPORTED_POSITIONS = 20
MAX_ANALYSED_SEQUENCES = 2 * REQUIRED_SEQUENCE_COUNT

API_PREFIX = "/api"
API_DOCS_URL = f"{API_PREFIX}/docs"
API_OPENAPI_URL = f"{API_PREFIX}/openapi.json"

ENV_AMINO_ACIDS_CSV = "AMINO_ACIDS_CSV"
ENV_ALLOWED_KINDS = "ALLOWED_KINDS"
ENV_SERVE_FRONTEND = "SERVE_FRONTEND"
ENV_FRONTEND_DIST = "FRONTEND_DIST"

# config.py is at <repo>/backend/app/config.py
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ALPHABET_CSV = REPO_ROOT / "data" / "amino-acids.csv"
DEFAULT_FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"

_BOOLEAN_VALUES = {"true": True, "false": False}


@dataclass(frozen=True)
class Settings:
    alphabet_csv: Path
    allowed_kinds: frozenset[str] | None
    serve_frontend: bool
    frontend_dist: Path
    max_experiments: int = MAX_EXPERIMENTS

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        return cls(
            alphabet_csv=Path(env.get(ENV_AMINO_ACIDS_CSV) or DEFAULT_ALPHABET_CSV),
            allowed_kinds=_parse_allowed_kinds(env.get(ENV_ALLOWED_KINDS, "")),
            serve_frontend=_parse_serve_frontend(env.get(ENV_SERVE_FRONTEND, "false")),
            frontend_dist=Path(env.get(ENV_FRONTEND_DIST) or DEFAULT_FRONTEND_DIST),
        )


def _parse_allowed_kinds(raw: str) -> frozenset[str] | None:
    kinds = frozenset(part.strip() for part in raw.split(",") if part.strip())
    # An empty set would reject every kind; "unset" must mean "allow all".
    return kinds or None


def _parse_serve_frontend(raw: str) -> bool:
    try:
        return _BOOLEAN_VALUES[raw.strip().lower()]
    except KeyError:
        raise ValueError(
            f"{ENV_SERVE_FRONTEND} must be 'true' or 'false', got {raw!r}"
        ) from None
