from uuid import UUID, uuid4

import pytest
from dramatiq.brokers.redis import RedisBroker
from psycopg_pool import AsyncConnectionPool

from serch.application.outbox.service import OutboxService
from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.domain.runs.errors import RunIdTakenError
from serch.domain.runs.models import Workflow
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxUnitOfWork
from serch.infrastructure.queue.dramatiq import DramatiqJobQueue
from tests.integration.support.runs import read_messages, read_outbox

SINGLE = Workflow("single", 1)


@pytest.fixture
async def project_id(project_service: ProjectService, ada_id: UUID) -> UUID:
    """An empty project of Ada."""

    return (await project_service.create_project(ada_id, "Attention")).id


async def test_chat_starts_with_its_question_a_run_and_a_job_for_its_title(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, project_id: UUID
) -> None:
    run_id = uuid4()
    chat = await run_service.start_chat(ada_id, project_id, run_id, "Why?", SINGLE)

    assert (chat.title, chat.is_title_pending) == ("Why?", True)
    assert await read_messages(pool, chat.id) == [("user", "Why?")]
    assert await read_outbox(pool) == [
        ("run", {"run_id": str(run_id)}),
        ("chat-title", {"chat_id": str(chat.id)}),
    ]


async def test_question_sent_again_returns_the_same_chat(
    run_service: RunService,
    project_service: ProjectService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    project_id: UUID,
) -> None:
    run_id = uuid4()
    chat = await run_service.start_chat(ada_id, project_id, run_id, "Why?", SINGLE)

    assert await run_service.start_chat(ada_id, project_id, run_id, "Why?", SINGLE) == chat
    assert await project_service.list_chats(ada_id, project_id) == [chat]
    assert await read_messages(pool, chat.id) == [("user", "Why?")]
    assert len(await read_outbox(pool)) == 2


async def test_run_id_of_another_project_is_refused_and_leaves_no_chat(
    run_service: RunService, project_service: ProjectService, ada_id: UUID, project_id: UUID
) -> None:
    run_id = uuid4()
    await run_service.start_chat(ada_id, project_id, run_id, "Why?", SINGLE)
    other_project = await project_service.create_project(ada_id, "Memory")

    with pytest.raises(RunIdTakenError):
        await run_service.start_chat(ada_id, other_project.id, run_id, "Why?", SINGLE)

    assert await project_service.list_chats(ada_id, other_project.id) == []


async def test_relay_adds_the_title_job_to_its_own_queue(
    run_service: RunService,
    pool: AsyncConnectionPool,
    broker: RedisBroker,
    ada_id: UUID,
    project_id: UUID,
) -> None:
    chat = await run_service.start_chat(ada_id, project_id, uuid4(), "Why?", SINGLE)
    await OutboxService(
        lambda: PostgresOutboxUnitOfWork(pool), DramatiqJobQueue(broker)
    ).deliver_messages()

    message = next(broker.consume("chat-titles", timeout=10))
    assert message is not None
    assert (message.actor_name, message.args) == ("chat-title", (str(chat.id),))
    assert await read_outbox(pool) == []


async def test_generated_title_is_saved_once_and_only_for_its_chat(
    run_service: RunService, project_service: ProjectService, ada_id: UUID, project_id: UUID
) -> None:
    other_chat = await run_service.start_chat(ada_id, project_id, uuid4(), "Why?", SINGLE)
    chat = await run_service.start_chat(ada_id, project_id, uuid4(), "How?", SINGLE)
    assert await project_service.find_question_to_title(chat.id) == "How?"

    await project_service.finish_title(chat.id, "How it works")
    await project_service.finish_title(chat.id, "Second delivery")

    titled_chat = await project_service.get_chat(ada_id, chat.id)
    assert (titled_chat.title, titled_chat.is_title_pending) == ("How it works", False)
    assert await project_service.find_question_to_title(chat.id) is None
    assert await project_service.get_chat(ada_id, other_chat.id) == other_chat


async def test_generated_title_does_not_replace_the_one_the_user_chose(
    run_service: RunService, project_service: ProjectService, ada_id: UUID, project_id: UUID
) -> None:
    chat = await run_service.start_chat(ada_id, project_id, uuid4(), "Why?", SINGLE)
    renamed_chat = await project_service.rename_chat(ada_id, chat.id, "My title")

    await project_service.finish_title(chat.id, "Generated")

    assert await project_service.get_chat(ada_id, chat.id) == renamed_chat


async def test_first_title_becomes_final_without_a_generated_one(
    run_service: RunService, project_service: ProjectService, ada_id: UUID, project_id: UUID
) -> None:
    chat = await run_service.start_chat(ada_id, project_id, uuid4(), "Why?", SINGLE)

    await project_service.finish_title(chat.id, None)

    final_chat = await project_service.get_chat(ada_id, chat.id)
    assert (final_chat.title, final_chat.is_title_pending) == ("Why?", False)
