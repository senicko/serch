import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from httpx2 import AsyncClient
from redis.asyncio import Redis
from starlette.types import ASGIApp, Message

from serch.domain.runs.models import RunEvent


def parse_events(body: str) -> list[RunEvent]:
    """Return the events of a server-sent event stream. Comments are left out."""

    frames = [frame for frame in body.split("\n\n") if frame and not frame.startswith(":")]
    return [json.loads(frame.removeprefix("data: ")) for frame in frames]


@asynccontextmanager
async def open_run_stream(app: ASGIApp, client: AsyncClient, run_id: UUID) -> AsyncGenerator[None]:
    """
    Keep the event stream of a run open, as a browser does, and disconnect at the end of the block.

    `AsyncClient` cannot do this, because it returns a response only when the app has finished it.

    Raises:
        TimeoutError: The app did not stop within a second after the disconnect.
    """

    request = client.build_request("GET", f"/runs/{run_id}/events")
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {
            "version": "3.0",
            "spec_version": "2.3",
        },
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": request.url.path,
        "raw_path": request.url.raw_path,
        "query_string": b"",
        "headers": [(name.lower(), value) for name, value in request.headers.raw],
    }
    is_disconnected = asyncio.Event()

    async def receive() -> Message:
        await is_disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(_: Message) -> None:
        pass

    response = asyncio.ensure_future(app(scope, receive, send))

    try:
        yield
    finally:
        is_disconnected.set()
        await asyncio.wait_for(response, timeout=1)


async def list_waiting_readers(redis: Redis) -> list[str]:
    """Return the IDs of the connections that wait for events in the test database."""

    database = str(redis.connection_pool.connection_kwargs["db"])

    return [
        client["id"]
        for client in await redis.client_list()
        if client["db"] == database and "b" in client["flags"]
    ]


async def wait_for_readers(redis: Redis, count: int) -> None:
    """Wait until exactly `count` connections wait for events."""

    async with asyncio.timeout(5):
        while True:
            if len(await list_waiting_readers(redis)) == count:
                return

            await asyncio.sleep(0.01)
