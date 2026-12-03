import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.config import MAX_EXPERIMENTS
from app.validation import Analysis


@dataclass(frozen=True)
class Experiment:
    id: str
    name: str
    created_at: datetime
    sequences: tuple[str, ...]
    analysis: Analysis


class DuplicateNameError(Exception):
    def __init__(self, existing: Experiment) -> None:
        super().__init__(f"Name already used by {existing.id}")
        self.existing = existing


class StoreFullError(Exception):
    def __init__(self, limit: int) -> None:
        super().__init__(f"Store holds the maximum of {limit} experiments")
        self.limit = limit


class ExperimentRepository(Protocol):
    """Cloud boundary: a database version replaces the in-memory class."""

    def add_if_name_unique(
        self, name: str, sequences: Sequence[str], analysis: Analysis
    ) -> Experiment: ...

    def list_newest_first(self) -> list[Experiment]: ...

    def get(self, experiment_id: str) -> Experiment | None: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


class InMemoryExperimentRepository:
    def __init__(
        self,
        max_experiments: int = MAX_EXPERIMENTS,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._max_experiments = max_experiments
        self._clock = clock
        self._by_id: dict[str, Experiment] = {}  # dict keeps insertion order
        self._by_folded_name: dict[str, Experiment] = {}
        self._next_number = 1
        self._lock = threading.Lock()

    def add_if_name_unique(
        self, name: str, sequences: Sequence[str], analysis: Analysis
    ) -> Experiment:
        # One lock holds the name check, the ID, and the insert together, so
        # two simultaneous requests cannot make a duplicate name or ID. The
        # lock protects against threads (a thread-pool route, or more threads
        # in one worker). An async version needs asyncio.Lock.
        with self._lock:
            existing = self._by_folded_name.get(name.casefold())
            if existing is not None:
                raise DuplicateNameError(existing)
            if len(self._by_id) >= self._max_experiments:
                raise StoreFullError(self._max_experiments)
            experiment = Experiment(
                id=f"EXP-{self._next_number:04d}",
                name=name,
                created_at=self._clock(),
                sequences=tuple(sequences),
                analysis=analysis,
            )
            self._next_number += 1
            self._by_id[experiment.id] = experiment
            self._by_folded_name[name.casefold()] = experiment
            return experiment

    def list_newest_first(self) -> list[Experiment]:
        with self._lock:
            return list(reversed(self._by_id.values()))

    def get(self, experiment_id: str) -> Experiment | None:
        # People type IDs, so the case of the letters must not matter.
        with self._lock:
            return self._by_id.get(experiment_id.upper())
