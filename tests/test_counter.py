"""Unit, hardening, and multi-threaded concurrency tests for TallyCounter."""

import pickle
import threading

import pytest

from tally_app.counter import (
    ABSOLUTE_MAX_COUNT,
    DEFAULT_MAX_COUNT,
    MIN_COUNT,
    TallyCounter,
)


def test_initial_state() -> None:
    counter = TallyCounter()
    assert counter.value == 0
    assert counter.max_count == DEFAULT_MAX_COUNT
    assert counter.can_decrement is False
    assert counter.can_increment is True


def test_increment_and_decrement_accuracy() -> None:
    counter = TallyCounter()
    assert counter.increment() == 1
    assert counter.can_decrement is True
    assert counter.increment() == 2
    assert counter.decrement() == 1
    assert counter.decrement() == 0
    assert counter.can_decrement is False


def test_hard_floor_at_zero() -> None:
    counter = TallyCounter()
    for _ in range(50):
        assert counter.decrement() == MIN_COUNT
    assert counter.value == 0
    assert counter.can_decrement is False


def test_upper_cap_enforcement() -> None:
    counter = TallyCounter(max_count=3)
    assert counter.increment() == 1
    assert counter.increment() == 2
    assert counter.increment() == 3
    assert counter.can_increment is False
    assert counter.increment() == 3
    assert counter.value == 3
    assert counter.decrement() == 2
    assert counter.can_increment is True


def test_reset_clears_count_to_zero() -> None:
    counter = TallyCounter()
    for _ in range(7):
        counter.increment()
    assert counter.reset() == 0
    assert counter.value == 0
    assert counter.can_decrement is False


@pytest.mark.parametrize("bad_value", [True, False, 1.5, "10", None])
def test_invalid_max_count_type_rejected(bad_value: object) -> None:
    with pytest.raises(TypeError):
        TallyCounter(max_count=bad_value)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_value", [-10, -1, 0, ABSOLUTE_MAX_COUNT + 1])
def test_invalid_max_count_range_rejected(bad_value: int) -> None:
    with pytest.raises(ValueError):
        TallyCounter(max_count=bad_value)


def test_slots_and_attribute_hardening() -> None:
    counter = TallyCounter()
    assert not hasattr(counter, "__dict__")

    with pytest.raises(AttributeError):
        counter._count = 42  # type: ignore[misc]

    with pytest.raises(AttributeError):
        counter._max_count = 10  # type: ignore[misc]

    with pytest.raises(AttributeError):
        counter._lock = threading.Lock()  # type: ignore[misc]

    with pytest.raises(AttributeError):
        counter.extra = 1  # type: ignore[attr-defined]

    with pytest.raises(AttributeError):
        del counter._count  # type: ignore[misc]


def test_serialization_disabled() -> None:
    counter = TallyCounter()
    with pytest.raises(TypeError):
        pickle.dumps(counter)


def test_concurrent_increments_exact() -> None:
    counter = TallyCounter()
    threads_count = 16
    ops_per_thread = 5_000
    barrier = threading.Barrier(threads_count)

    def worker() -> None:
        barrier.wait()
        for _ in range(ops_per_thread):
            counter.increment()

    threads = [threading.Thread(target=worker) for _ in range(threads_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert counter.value == threads_count * ops_per_thread


def test_concurrent_decrements_never_negative() -> None:
    counter = TallyCounter()
    threads_count = 16
    ops_per_thread = 2_000
    barrier = threading.Barrier(threads_count)

    def worker() -> None:
        barrier.wait()
        for _ in range(ops_per_thread):
            assert counter.decrement() >= 0

    threads = [threading.Thread(target=worker) for _ in range(threads_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert counter.value == 0


def test_concurrent_mixed_ops_respect_bounds() -> None:
    cap = 50
    counter = TallyCounter(max_count=cap)
    threads_count = 16
    ops_per_thread = 2_000
    barrier = threading.Barrier(threads_count)

    def worker(tid: int) -> None:
        barrier.wait()
        for i in range(ops_per_thread):
            val = counter.increment() if (tid + i) % 2 == 0 else counter.decrement()
            assert 0 <= val <= cap

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(threads_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert 0 <= counter.value <= cap


def test_concurrent_increments_respect_small_cap() -> None:
    cap = 25
    counter = TallyCounter(max_count=cap)
    threads_count = 16
    ops_per_thread = 1_000
    barrier = threading.Barrier(threads_count)

    def worker() -> None:
        barrier.wait()
        for _ in range(ops_per_thread):
            assert counter.increment() <= cap

    threads = [threading.Thread(target=worker) for _ in range(threads_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert counter.value == cap
