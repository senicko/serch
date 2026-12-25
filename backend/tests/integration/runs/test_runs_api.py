import asyncio
from contextlib import AsyncExitStack
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis
from starlette.types import ASGIApp

from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.domain.runs.models import Workflow
from serch.infrastructure.persistence.redis.event_log import RedisEventLog
from tests.integration.support.runs import read_messages, read_run, set_citations
from tests.integration.support.streams import open_run_stream, parse_events, wait_for_readers
from tests.integration.support.users import create_logged_in_client

SINGLE = Workflow("single", 1)


@pytest.fixture
async def ada(app: ASGIApp, pool: AsyncConnectionPool, ada_id: UUID) -> AsyncClient:
    user_id, client = await create_logged_in_client(app, pool, "ada@example.com")
    assert user_id == ada_id
    return client


@pytest.fixture
async def bob(app: ASGIApp, pool: AsyncConnectionPool) -> AsyncClient:
    return (await create_logged_in_client(app, pool, "bob@example.com"))[1]


def create_input(chat_id: UUID, run_id: UUID, question: str = "Why?") -> dict[str, Any]:
    messages = [
        {
            "id": "m1",
            "role": "user",
            "content": question,
        }
    ]

    return {
        "threadId": str(chat_id),
        "runId": str(run_id),
        "messages": messages,
    }


async def test_answer_is_streamed_live_and_can_be_read_again(
    ada: AsyncClient,
    run_service: RunService,
    pool: AsyncConnectionPool,
    redis: Redis,
    chat_id: UUID,
) -> None:
    run_id = uuid4()
    run_input = create_input(chat_id, run_id)

    started = {
        "type": "RUN_STARTED",
        "threadId": str(chat_id),
        "runId": str(run_id),
    }

    text_start = {
        "type": "TEXT_MESSAGE_START",
        "messageId": "m2",
        "role": "assistant",
    }

    text = {
        "type": "TEXT_MESSAGE_CONTENT",
        "messageId": "m2",
    }

    text_end = {
        "type": "TEXT_MESSAGE_END",
        "messageId": "m2",
    }

    finished = {
        "type": "RUN_FINISHED",
        "threadId": str(chat_id),
        "runId": str(run_id),
    }

    first_part = [started, text_start, text | {"delta": "Be"}]
    second_part = [text | {"delta": "cause.\n\nReally: ünïcode"}, text_end]
    saved = [
        started,
        text_start,
        text | {"delta": "Because.\n\nReally: ünïcode"},
        text_end,
        finished,
    ]

    asking = asyncio.create_task(ada.post(f"/chats/{chat_id}/runs", json=run_input))
    await wait_for_readers(redis, 1)

    event_log = RedisEventLog(redis)
    run = await run_service.claim_run(run_id)
    assert run is not None
    await event_log.open(run)
    await event_log.append(run, first_part)

    reconnecting = asyncio.create_task(ada.get(f"/runs/{run_id}/events"))
    await wait_for_readers(redis, 2)

    await event_log.append(run, second_part)
    await run_service.complete_run(run, "Because.\n\nReally: ünïcode", saved)
    await event_log.append(run, [finished])

    for request in (asking, reconnecting):
        response = await asyncio.wait_for(request, timeout=5)
        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/event-stream")
        assert parse_events(response.text) == [*first_part, *second_part, finished]

    for response in (
        await ada.get(f"/runs/{run_id}/events"),
        await ada.post(f"/chats/{chat_id}/runs", json=run_input),
    ):
        assert parse_events(response.text) == saved

    assert await read_messages(pool, chat_id) == [
        ("user", "Why?"),
        ("assistant", "Because.\n\nReally: ünïcode"),
    ]


async def test_cancelling_a_queued_run_ends_its_stream(
    ada: AsyncClient,
    run_service: RunService,
    redis: Redis,
    ada_id: UUID,
    chat_id: UUID,
    short_idle_interval: None,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    reading = asyncio.create_task(ada.get(f"/runs/{run.id}/events"))
    await wait_for_readers(redis, 1)

    response = await ada.post(f"/runs/{run.id}/cancel")
    assert (response.status_code, response.content) == (202, b"")

    events = parse_events((await asyncio.wait_for(reading, timeout=5)).text)
    assert [event["type"] for event in events] == ["RUN_STARTED", "RUN_FINISHED"]
    assert events[-1]["outcome"] == {"type": "cancelled"}


async def test_deleting_the_chat_ends_the_stream(
    ada: AsyncClient,
    run_service: RunService,
    redis: Redis,
    ada_id: UUID,
    chat_id: UUID,
    short_idle_interval: None,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    reading = asyncio.create_task(ada.get(f"/runs/{run.id}/events"))
    await wait_for_readers(redis, 1)
    assert (await ada.delete(f"/chats/{chat_id}")).status_code == 204

    events = parse_events((await asyncio.wait_for(reading, timeout=5)).text)
    assert [event["type"] for event in events] == ["RUN_STARTED", "RUN_ERROR"]


async def test_disconnected_browser_stops_the_reader_but_not_the_run(
    app: ASGIApp,
    ada: AsyncClient,
    run_service: RunService,
    pool: AsyncConnectionPool,
    redis: Redis,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)

    async with open_run_stream(app, ada, run.id):
        await wait_for_readers(redis, 1)

    await wait_for_readers(redis, 0)
    stored = await read_run(pool, run.id)
    assert (stored["status"], stored["cancel_requested_at"]) == ("queued", None)


async def test_waiting_streams_do_not_use_up_the_database_connections(
    app: ASGIApp,
    ada: AsyncClient,
    run_service: RunService,
    redis: Redis,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)

    async with AsyncExitStack() as streams:
        for _ in range(11):
            await streams.enter_async_context(open_run_stream(app, ada, run.id))

        await wait_for_readers(redis, 11)
        assert (await asyncio.wait_for(ada.get("/health"), timeout=1)).status_code == 200


async def test_runs_are_listed_oldest_first_with_their_messages(
    ada: AsyncClient,
    run_service: RunService,
    project_service: ProjectService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    path = f"/chats/{chat_id}/runs"
    assert (await ada.get(path)).json() == {"runs": []}

    completed, failed, queued = UUID(int=3), UUID(int=2), UUID(int=1)

    await run_service.start_run(ada_id, chat_id, completed, "First", SINGLE)
    run = await run_service.claim_run(completed)
    assert run is not None
    await run_service.complete_run(run, "Because.", [])
    await set_citations(pool, completed, ["chunk-1", "chunk-2"])

    await run_service.start_run(ada_id, chat_id, failed, "Second", SINGLE)
    run = await run_service.claim_run(failed)
    assert run is not None
    await run_service.fail_run(run, "run-timed-out", [])

    await run_service.start_run(ada_id, chat_id, queued, "Third", SINGLE)

    project = await project_service.create_project(ada_id, "Memory")
    other_chat = await project_service.create_chat(ada_id, project.id, None)
    await run_service.start_run(ada_id, other_chat.id, uuid4(), "Elsewhere", SINGLE)

    response = await ada.get(path)
    assert response.status_code == 200
    runs = response.json()["runs"]

    for run_json, run_id in zip(runs, (completed, failed, queued), strict=True):
        assert run_json.pop("id") == str(run_id)
        assert (
            run_json.pop("created_at") == (await read_run(pool, run_id))["created_at"].isoformat()
        )
        assert all(UUID(message.pop("id")) for message in run_json["messages"])

    citations = {"metadata": {"serch.citations": ["chunk-1", "chunk-2"]}}
    assert runs == [
        {
            "status": "completed",
            "error_code": None,
            "messages": [
                {
                    "role": "user",
                    "content": "First",
                },
                {
                    "role": "assistant",
                    "content": "Because.",
                }
                | citations,
            ],
        },
        {
            "status": "failed",
            "error_code": "run-timed-out",
            "messages": [
                {
                    "role": "user",
                    "content": "Second",
                }
            ],
        },
        {
            "status": "queued",
            "error_code": None,
            "messages": [
                {
                    "role": "user",
                    "content": "Third",
                }
            ],
        },
    ]


async def test_other_users_cannot_see_start_or_cancel_runs(
    bob: AsyncClient,
    run_service: RunService,
    project_service: ProjectService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    before = await read_run(pool, run.id)
    project = await project_service.create_project(ada_id, "Memory")
    empty_chat = await project_service.create_chat(ada_id, project.id, None)

    for foreign_id in (chat_id, empty_chat.id):
        for method in ("GET", "POST"):
            unknown_id = uuid4()
            unknown = await bob.request(
                method, f"/chats/{unknown_id}/runs", json=create_input(unknown_id, uuid4())
            )
            foreign = await bob.request(
                method, f"/chats/{foreign_id}/runs", json=create_input(foreign_id, uuid4())
            )
            assert unknown.json()["type"] == "/problems/chat-not-found"
            assert (foreign.status_code, foreign.json()) == (404, unknown.json())

    for method, action in (("GET", "events"), ("POST", "cancel")):
        unknown = await bob.request(method, f"/runs/{uuid4()}/{action}")
        foreign = await asyncio.wait_for(bob.request(method, f"/runs/{run.id}/{action}"), timeout=5)
        assert unknown.json()["type"] == "/problems/run-not-found"
        assert (foreign.status_code, foreign.json()) == (404, unknown.json())

    assert await read_run(pool, run.id) == before
    assert await read_messages(pool, chat_id) == [("user", "Why?")]
    assert await read_messages(pool, empty_chat.id) == []
