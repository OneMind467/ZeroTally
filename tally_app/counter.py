"""Isolated, thread-safe, volatile RAM-only tally counter engine.

Security invariants:
- Count initializes to 0 on launch (no persistence).
- Hard floor at 0 (never negative).
- Safe bounded upper cap to prevent unbounded integer growth.
- All reads and mutations are protected by a threading.Lock.
- Fixed __slots__ with blocked external attribute mutation/deletion.
- Serialization/pickling disabled to preserve volatile RAM-only state.
- Zero file I/O, zero network imports, zero logging, zero print output.
"""

import threading
from typing import Any, NoReturn

MIN_COUNT: int = 0
DEFAULT_MAX_COUNT: int = 999_999_999
ABSOLUTE_MAX_COUNT: int = 2_147_483_647


class TallyCounter:
    """Thread-safe bounded tally counter restricted to volatile memory."""

    __slots__ = ("_count", "_max_count", "_lock")

    _count: int
    _max_count: int
    _lock: threading.Lock

    def __init__(self, max_count: int = DEFAULT_MAX_COUNT) -> None:
        if isinstance(max_count, bool) or not isinstance(max_count, int):
            raise TypeError("max_count must be an integer")
        if max_count < 1 or max_count > ABSOLUTE_MAX_COUNT:
            raise ValueError(
                f"max_count must be between 1 and {ABSOLUTE_MAX_COUNT}"
            )
        object.__setattr__(self, "_count", MIN_COUNT)
        object.__setattr__(self, "_max_count", max_count)
        object.__setattr__(self, "_lock", threading.Lock())

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError("TallyCounter attributes are read-only")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError("TallyCounter attributes cannot be deleted")

    def __getstate__(self) -> NoReturn:
        raise TypeError("TallyCounter is volatile RAM-only and cannot be serialized")

    def __reduce__(self) -> NoReturn:
        raise TypeError("TallyCounter is volatile RAM-only and cannot be serialized")

    def __reduce_ex__(self, protocol: Any) -> NoReturn:
        raise TypeError("TallyCounter is volatile RAM-only and cannot be serialized")

    @property
    def value(self) -> int:
        with self._lock:
            return self._count

    @property
    def max_count(self) -> int:
        return self._max_count

    @property
    def can_decrement(self) -> bool:
        with self._lock:
            return self._count > MIN_COUNT

    @property
    def can_increment(self) -> bool:
        with self._lock:
            return self._count < self._max_count

    def increment(self) -> int:
        """Atomically increment the counter by 1 up to max_count."""
        with self._lock:
            if self._count < self._max_count:
                object.__setattr__(self, "_count", self._count + 1)
            return self._count

    def decrement(self) -> int:
        """Atomically decrement the counter by 1 down to MIN_COUNT (0)."""
        with self._lock:
            if self._count > MIN_COUNT:
                object.__setattr__(self, "_count", self._count - 1)
            return self._count

    def reset(self) -> int:
        """Atomically clear the count back to MIN_COUNT (0)."""
        with self._lock:
            object.__setattr__(self, "_count", MIN_COUNT)
            return MIN_COUNT
