"""Injectable clock and sleep, so time-based rules can be tested without waiting."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

Clock = Callable[[], datetime]
Sleeper = Callable[[float], Awaitable[None]]


def utc_now() -> datetime:
    return datetime.now(UTC)


def get_clock() -> Clock:
    return utc_now


def get_sleeper() -> Sleeper:
    return asyncio.sleep
