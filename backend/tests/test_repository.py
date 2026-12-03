import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest

from app.repository import (
    DuplicateNameError,
    InMemoryExperimentRepository,
    StoreFullError,
)
from app.validation import analyse_sequences
from tests.sequence_sets import ACCEPT_SET, ALL_CODES

ANALYSIS = analyse_sequences(ACCEPT_SET, ALL_CODES)
FIXED_TIME = datetime(2026, 12, 2, 14, 3, tzinfo=UTC)


def make_repo(max_experiments=1000):
    return InMemoryExperimentRepository(
        max_experiments=max_experiments, clock=lambda: FIXED_TIME
    )


def make_slow_repo():
    # The clock runs inside the lock, between the check and the insert. The
    # sleep gives other threads time to enter there if the lock is missing.
    def slow_clock():
        time.sleep(0.001)
        return FIXED_TIME

    return InMemoryExperimentRepository(clock=slow_clock)


def add(repo, name):
    return repo.add_if_name_unique(name, ACCEPT_SET, ANALYSIS)


def test_d6_ids_are_sequential_with_creation_time():
    repo = make_repo()
    first, second = add(repo, "A"), add(repo, "B")
    assert (first.id, second.id) == ("EXP-0001", "EXP-0002")
    assert first.created_at == FIXED_TIME


def test_d6_duplicate_name_is_case_insensitive():
    repo = make_repo()
    add(repo, "Screen 1")
    with pytest.raises(DuplicateNameError) as raised:
        add(repo, "screen 1")
    assert (raised.value.existing.id, raised.value.existing.name) == (
        "EXP-0001",
        "Screen 1",
    )


def test_d7_store_full():
    repo = make_repo(max_experiments=2)
    add(repo, "A")
    add(repo, "B")
    with pytest.raises(StoreFullError) as raised:
        add(repo, "C")
    assert raised.value.limit == 2


def test_d6_duplicate_is_checked_before_full():
    repo = make_repo(max_experiments=1)
    add(repo, "A")
    with pytest.raises(DuplicateNameError):
        add(repo, "a")


def test_d9_list_is_newest_first():
    repo = make_repo()
    for name in ["A", "B", "C"]:
        add(repo, name)
    assert [e.id for e in repo.list_newest_first()] == [
        "EXP-0003",
        "EXP-0002",
        "EXP-0001",
    ]


def test_d6_get_ignores_id_case_and_returns_none_when_missing():
    repo = make_repo()
    add(repo, "A")
    assert repo.get("exp-0001").name == "A"
    assert repo.get("EXP-0099") is None


def test_d2_simultaneous_creates_with_one_name_give_one_experiment():
    repo = make_slow_repo()
    barrier = threading.Barrier(32)

    def create():
        barrier.wait()
        try:
            return add(repo, "Same").id
        except DuplicateNameError:
            return None

    with ThreadPoolExecutor(max_workers=32) as pool:
        results = list(pool.map(lambda _: create(), range(32)))
    assert len([r for r in results if r]) == 1


def test_d2_simultaneous_creates_give_unique_ids():
    repo = make_slow_repo()
    barrier = threading.Barrier(32)

    def create(i):
        if i < 32:
            barrier.wait()
        return add(repo, f"Name {i}").id

    with ThreadPoolExecutor(max_workers=32) as pool:
        ids = list(pool.map(create, range(200)))
    assert len(set(ids)) == 200
