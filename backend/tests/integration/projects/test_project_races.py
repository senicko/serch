import asyncio
from uuid import uuid4

import pytest
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.domain.projects.errors import ProjectNotFoundError
from serch.domain.runs.models import Workflow
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from tests.integration.support.connections import wait_until_blocked_by
from tests.integration.support.users import create_logged_in_client


async def test_chat_cannot_be_started_in_a_project_that_is_being_deleted(
    app: ASGIApp, pool: AsyncConnectionPool
) -> None:
    user_id, _ = await create_logged_in_client(app, pool, "ada@example.com")
    project_service = ProjectService(lambda: PostgresProjectUnitOfWork(pool))
    run_service = RunService(lambda: PostgresRunUnitOfWork(pool))
    project = await project_service.create_project(user_id, "Attention")

    async with PostgresProjectUnitOfWork(pool) as uow:
        assert await uow.project_repo.delete_project(user_id, project.id)
        chat = asyncio.create_task(
            run_service.start_chat(user_id, project.id, uuid4(), "Why?", Workflow("single", 1))
        )

        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

        with pytest.raises(ProjectNotFoundError):
            await asyncio.wait_for(chat, timeout=5)
