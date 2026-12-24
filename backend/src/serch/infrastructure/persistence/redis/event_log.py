import json
from collections.abc import AsyncGenerator, Iterable, Mapping, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from redis.exceptions import ResponseError

from serch.domain.runs.errors import RunLostError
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
    Event log with one Redis Stream per run.

    Each append is one stream entry. The entry ID starts with the attempt that added it, and Redis
    refuses an ID below the latest one. So an attempt cannot append once a later one opened the log.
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
            streams: Any = await self._client.xread({key: latest_id}, block=block)
            if not streams:
                yield []
                continue

            [(_, entries)] = streams
            latest_id = entries[-1][0]

            if events := parse_entries(entries):
                yield events

    async def expire(self, run_id: UUID) -> None:
        await self._client.expire(get_log_key(run_id), ENDED_LIFETIME)


def get_log_key(run_id: UUID) -> str:
    return f"runs:{run_id}:events"


def parse_entries(entries: Iterable[tuple[bytes, Mapping[bytes, bytes]]]) -> list[RunEvent]:
    """Return the events of all given stream entries in one list."""

    return [event for _, fields in entries for event in json.loads(fields[b"events"])]


async def execute_unless_lost(pipeline: Pipeline) -> list[Any]:
    """
    Execute the commands and return their replies.

    Raises:
        RunLostError: Redis refused to add an entry, because a later attempt has opened the log.
    """

    try:
        return await pipeline.execute()
    except ResponseError as error:
        if "equal or smaller" not in str(error):
            raise

        raise RunLostError from error
