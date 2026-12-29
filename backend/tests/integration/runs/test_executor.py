import asyncio
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import create_autospec
from uuid import UUID, uuid4

import pytest
from langgraph.checkpoint.base import BaseCheckpointSaver
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis

from serch.agents.executor import LangGraphRunExecutor
from serch.application.knowledge.service import KnowledgeService
from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.dependencies import load_settings
from serch.domain.runs.models import RunEvent, Workflow
from serch.infrastructure.persistence.postgres.checkpoints import open_checkpointer
from serch.infrastructure.persistence.redis.event_log import RedisEventLog
from tests.integration.support.projects import insert_chat
from tests.integration.support.runs import read_messages, read_run
from tests.unit.support.scripted_model import After, ScriptedChatModel, Turn, text, tool_call

RESEARCH = Workflow("research", 1)
NEVER = After("the end of the test")


@pytest.fixture
async def checkpointer(pool: AsyncConnectionPool) -> AsyncIterator[BaseCheckpointSaver]:
    async with open_checkpointer(load_settings().database_url, max_pool_size=4) as checkpointer:
        yield checkpointer


@pytest.fixture
def event_log(redis: Redis) -> RedisEventLog:
    return RedisEventLog(redis)


@pytest.fixture
def knowledge_service() -> Any:  # noqa: ANN401
    """The documents that agents can read, which are none."""

    knowledge_service = create_autospec(KnowledgeService, instance=True)
    knowledge_service.list_documents.return_value = []

    return knowledge_service


async def wait_for_text(event_log: RedisEventLog, run_id: UUID, delta: str) -> None:
    """Wait until a text has been published for readers of the run."""

    async with asyncio.timeout(5):
        async for events in event_log.follow(run_id):
            if any(event.get("delta") == delta for event in events):
                return


async def read_log(redis: Redis, event_log: RedisEventLog, run_id: UUID) -> list[RunEvent]:
    """Return everything that a reader of an ended run gets from its log."""

    published: list[RunEvent] = []

    async with asyncio.timeout(5):
        async for events in event_log.follow(run_id):
            published += events

            if published[-1]["type"] in ("RUN_FINISHED", "RUN_ERROR"):
                break

    return published


async def test_second_worker_continues_an_answer_where_the_first_one_stopped(
    run_service: RunService,
    event_log: RedisEventLog,
    checkpointer: BaseCheckpointSaver,
    knowledge_service: KnowledgeService,
    pool: AsyncConnectionPool,
    redis: Redis,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", RESEARCH)
    ask_for_time: Turn = [tool_call("get_current_time", "call-1", '{"timezone": "UTC"}')]
    first_model = ScriptedChatModel(script={"Why?": [ask_for_time, [text("Becau"), NEVER]]})
    second_model = ScriptedChatModel(script={"Why?": [[text("Because.")]]})

    first_executor = LangGraphRunExecutor(
        run_service, event_log, first_model, checkpointer, knowledge_service
    )
    first_job = asyncio.create_task(first_executor.execute_run(run.id))
    await wait_for_text(event_log, run.id, "Becau")
    first_job.cancel()
    await asyncio.wait([first_job])

    second_executor = LangGraphRunExecutor(
        run_service, event_log, second_model, checkpointer, knowledge_service
    )
    await second_executor.execute_run(run.id)

    [request] = second_model.requests
    assert [message.type for message in request] == ["system", "human", "ai", "tool"]
    assert await read_messages(pool, chat_id) == [("user", "Why?"), ("assistant", "Because.")]

    stored_run = await read_run(pool, run.id)
    assert (stored_run["status"], stored_run["attempt"]) == ("completed", 2)
    assert stored_run["events"] == await read_log(redis, event_log, run.id)
    assert [(event["type"], event.get("metadata")) for event in stored_run["events"]] == [
        ("RUN_STARTED", None),
        ("TOOL_CALL_START", None),
        ("TOOL_CALL_ARGS", None),
        ("TOOL_CALL_END", None),
        ("TOOL_CALL_RESULT", None),
        ("TEXT_MESSAGE_START", None),
        ("TEXT_MESSAGE_CONTENT", None),
        ("TEXT_MESSAGE_END", {"serch.discarded": True}),
        ("TEXT_MESSAGE_START", None),
        ("TEXT_MESSAGE_CONTENT", None),
        ("TEXT_MESSAGE_END", None),
        ("RUN_FINISHED", None),
    ]

    [log_key] = await redis.keys("runs:*")
    assert await redis.ttl(log_key) <= 3600


async def test_model_gets_the_earlier_messages_of_this_chat_only(
    run_service: RunService,
    project_service: ProjectService,
    event_log: RedisEventLog,
    checkpointer: BaseCheckpointSaver,
    knowledge_service: KnowledgeService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    project = await project_service.create_project(ada_id, "Memory")
    other_chat_id = await insert_chat(pool, project.id)
    script = {
        "Why?": [[text("Because.")], [text("And so on.")]],
        "Other?": [[text("Another answer.")]],
    }
    model = ScriptedChatModel(script=script)
    executor = LangGraphRunExecutor(run_service, event_log, model, checkpointer, knowledge_service)

    for asked_chat_id, question in (
        (chat_id, "Why?"),
        (other_chat_id, "Other?"),
        (chat_id, "And?"),
    ):
        run = await run_service.start_run(ada_id, asked_chat_id, uuid4(), question, RESEARCH)
        await executor.execute_run(run.id)

    assert [message.text for message in model.requests[-1][1:]] == ["Why?", "Because.", "And?"]


async def test_nul_characters_of_a_model_do_not_prevent_an_answer(
    run_service: RunService,
    event_log: RedisEventLog,
    checkpointer: BaseCheckpointSaver,
    knowledge_service: KnowledgeService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", RESEARCH)
    ask_researcher: Turn = [tool_call("research", "call-1", '{"question": "Wh\\u0000at?"}')]
    script = {
        "Why?": [ask_researcher, [text("Be\0cause.")]],
        "Wh\0at?": [[text("Fin\0ding.")]],
    }
    model = ScriptedChatModel(script=script)
    await LangGraphRunExecutor(
        run_service, event_log, model, checkpointer, knowledge_service
    ).execute_run(run.id)

    assert await read_messages(pool, chat_id) == [("user", "Why?"), ("assistant", "Because.")]
    assert (await read_run(pool, run.id))["status"] == "completed"


async def test_agents_read_the_documents_of_the_project_that_contains_the_chat(
    run_service: RunService,
    project_service: ProjectService,
    event_log: RedisEventLog,
    checkpointer: BaseCheckpointSaver,
    knowledge_service: Any,  # noqa: ANN401
    pool: AsyncConnectionPool,
    ada_id: UUID,
) -> None:
    project = await project_service.create_project(ada_id, "Memory")
    chat_id = await insert_chat(pool, project.id)
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", RESEARCH)
    script = {"Why?": [[tool_call("list_documents", "call-1", "{}")], [text("Because.")]]}
    executor = LangGraphRunExecutor(
        run_service, event_log, ScriptedChatModel(script=script), checkpointer, knowledge_service
    )
    await executor.execute_run(run.id)

    knowledge_service.list_documents.assert_awaited_once_with(project.id)
