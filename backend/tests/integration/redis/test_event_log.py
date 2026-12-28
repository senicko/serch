import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from redis.asyncio import Redis

from serch.domain.runs.errors import EventLogUnavailableError, RunLostError
from serch.domain.runs.models import Run, RunEvent
from serch.infrastructure.persistence.redis.event_log import (
    RedisEventLog,
    create_event_log_client,
)
from tests.integration.support.streams import list_waiting_readers, wait_for_readers

A, B, C = (
    {
        "type": "CUSTOM",
        "name": name,
    }
    for name in ("A", "B", "C")
)


@pytest.fixture
def event_log(redis: Redis) -> RedisEventLog:
    return RedisEventLog(redis)


def create_run(run_id: UUID, attempt: int) -> Run:
    return Run(run_id, uuid4(), uuid4(), run_id, "single", 1, "running", attempt)


async def read_until_idle(event_log: RedisEventLog, run_id: UUID) -> list[RunEvent]:
    """Return the events in the log, as a new reader gets them."""

    received: list[RunEvent] = []

    async with aclosing(event_log.follow(run_id)) as batches:
        async for events in batches:
            if not events:
                break

            received += events

    return received


async def test_waiting_readers_get_new_events_and_do_not_delay_them(
    event_log: RedisEventLog, redis: Redis
) -> None:
    run = create_run(uuid4(), 1)
    await event_log.open(run)
    await event_log.append(run, [A, B])

    async def read_twice(batches: AsyncGenerator[list[RunEvent]]) -> list[list[RunEvent]]:
        async with aclosing(batches):
            return [await anext(batches), await anext(batches)]

    readers = [asyncio.create_task(read_twice(event_log.follow(run.id))) for _ in range(2)]
    await wait_for_readers(redis, 2)

    async with asyncio.timeout(1):
        await event_log.append(run, [C])
        assert await asyncio.gather(*readers) == [[[A, B], [C]], [[A, B], [C]]]


async def test_attempt_that_lost_its_run_cannot_append(
    event_log: RedisEventLog, short_idle_interval: None
) -> None:
    lost, current = create_run(run_id := uuid4(), 1), create_run(run_id, 2)
    assert await event_log.open(lost) == []
    await event_log.append(lost, [A])
    assert await event_log.open(current) == [A]

    with pytest.raises(RunLostError):
        await event_log.append(lost, [B])

    with pytest.raises(RunLostError):
        await event_log.open(lost)

    await event_log.append(current, [C])
    assert await read_until_idle(event_log, run_id) == [A, C]


async def test_log_that_redis_lost_does_not_start_in_the_middle(
    event_log: RedisEventLog, redis: Redis, short_idle_interval: None
) -> None:
    run = create_run(uuid4(), 1)
    await event_log.open(run)
    await event_log.append(run, [A])
    await redis.flushdb()
    await event_log.append(run, [B])

    assert await read_until_idle(event_log, run.id) == []


async def test_log_is_kept_for_an_hour_after_the_end_but_much_longer_before(
    event_log: RedisEventLog, redis: Redis
) -> None:
    run = create_run(uuid4(), 1)
    await event_log.open(run)
    [key] = await redis.keys()

    await redis.expire(key, 60)
    await event_log.append(run, [A])
    assert await redis.ttl(key) > timedelta(hours=12).total_seconds()

    await event_log.expire(run.id)
    assert 3500 < await redis.ttl(key) <= 3600


async def test_reading_fails_if_the_connection_is_lost(
    event_log: RedisEventLog, redis: Redis
) -> None:
    async with aclosing(event_log.follow(uuid4())) as batches:
        reading = asyncio.create_task(anext(batches))
        await wait_for_readers(redis, 1)
        [connection_id] = await list_waiting_readers(redis)
        await redis.client_kill_filter(_id=connection_id)

        with pytest.raises(EventLogUnavailableError):
            await asyncio.wait_for(reading, timeout=1)


async def test_writing_without_redis_is_reported_as_an_unavailable_log() -> None:
    async with create_event_log_client("redis://127.0.0.1:1/0") as redis:
        with pytest.raises(EventLogUnavailableError):
            await RedisEventLog(redis).append(create_run(uuid4(), 1), [A])
