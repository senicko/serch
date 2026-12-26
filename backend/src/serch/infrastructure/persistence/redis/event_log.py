import json
from collections.abc import AsyncGenerator, Generator, Iterable, Mapping, Sequence
from contextlib import contextmanager
from datetime import timedelta
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import ResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError

from serch.domain.runs.errors import EventLogUnavailableError, RunLostError
from serch.domain.runs.models import Run, RunEvent

ACTIVE_LIFETIME = timedelta(days=1)
"""How long a log is kept after the latest append. Only logs of abandoned runs get this old."""

ENDED_LIFETIME = timedelta(hours=1)
"""How long a log is kept after its run has ended."""

IDLE_INTERVAL = timedelta(seconds=2)
"""How long a reader waits for new events. The client gives up on any reply after 5 seconds."""

MAX_CONNECTIONS = 500
"""How many connections one process may open. Every waiting reader needs its own."""


def create_event_log_client(redis_url: str) -> Redis:
    """
    Create the Redis client for `RedisEventLog`. The caller closes it.

    It does not repeat a command after a lost connection. A repeated append could store its events
    twice, and a repeated read could miss events that a restarted Redis has lost.
    """

    return Redis.from_url(redis_url, max_connections=MAX_CONNECTIONS)


class RedisEventLog:
    """
    Event log that keeps the events of each run in its own Redis Stream.

    Every call of `append` adds one entry to the stream. Entry IDs have the form
    `<attempt>-<number>`, which lets Redis refuse entries from an attempt that is no longer the
    latest one.
    """

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def open(self, run: Run) -> list[RunEvent]:
        key = get_log_key(run.id)

        async with self._client.pipeline(transaction=True) as pipeline:
            pipeline.xadd(key, {"events": "[]"}, id=f"{run.attempt}-0")
            pipeline.expire(key, ACTIVE_LIFETIME)
            pipeline.xrange(key)
            _, _, entries = await execute_unless_lost(pipeline)

        return parse_entries(entries)

    async def append(self, run: Run, events: Sequence[RunEvent]) -> None:
        key = get_log_key(run.id)

        async with self._client.pipeline(transaction=True) as pipeline:
            pipeline.xadd(
                key, {"events": json.dumps(events)}, id=f"{run.attempt}-*", nomkstream=True
            )
            pipeline.expire(key, ACTIVE_LIFETIME)
            await execute_unless_lost(pipeline)

    async def follow(self, run_id: UUID) -> AsyncGenerator[list[RunEvent]]:
        key = get_log_key(run_id)
        latest_id = b"0"
        block = int(IDLE_INTERVAL.total_seconds() * 1000)

        while True:
            with report_connection_errors():
                streams: Any = await self._client.xread({key: latest_id}, block=block)

            if not streams:
                yield []
                continue

            [(_, entries)] = streams
            latest_id = entries[-1][0]

            if events := parse_entries(entries):
                yield events

    async def expire(self, run_id: UUID) -> None:
        with report_connection_errors():
            await self._client.expire(get_log_key(run_id), ENDED_LIFETIME)


def get_log_key(run_id: UUID) -> str:
    return f"runs:{run_id}:events"


def parse_entries(entries: Iterable[tuple[bytes, Mapping[bytes, bytes]]]) -> list[RunEvent]:
    """Return the events of all given stream entries in one list."""

    return [event for _, fields in entries for event in json.loads(fields[b"events"])]


@contextmanager
def report_connection_errors() -> Generator[None]:
    """
    Turn a lost connection to Redis into the error that `EventLog` promises.

    Raises:
        EventLogUnavailableError: Redis could not be reached or did not reply in time.
    """

    try:
        yield
    except (RedisConnectionError, RedisTimeoutError) as error:
        raise EventLogUnavailableError from error


async def execute_unless_lost(pipeline: Pipeline) -> list[Any]:
    """
    Execute the commands and return their replies.

    Raises:
        RunLostError: Redis refused to add an entry, because a later attempt has opened the log.
        EventLogUnavailableError: Redis could not be reached.
    """

    try:
        with report_connection_errors():
            return await pipeline.execute()
    except ResponseError as error:
        if "equal or smaller" not in str(error):
            raise

        raise RunLostError from error
