import asyncio

import pytest
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.application.projects.service import ProjectService
from serch.domain.projects.errors import ProjectNotFoundError
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from tests.integration.support.connections import wait_until_blocked_by
from tests.integration.support.users import create_logged_in_client


async def test_chat_cannot_be_created_in_a_project_that_is_being_deleted(
    app: ASGIApp, pool: AsyncConnectionPool
) -> None:
    user_id, _ = await create_logged_in_client(app, pool, "ada@example.com")
    project_service = ProjectService(lambda: PostgresProjectUnitOfWork(pool))
    project = await project_service.create_project(user_id, "Attention")

    async with PostgresProjectUnitOfWork(pool) as uow:
        assert await uow.project_repo.delete_project(user_id, project.id)
        chat = asyncio.create_task(project_service.create_chat(user_id, project.id, None))
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

        with pytest.raises(ProjectNotFoundError):
            await asyncio.wait_for(chat, timeout=5)
