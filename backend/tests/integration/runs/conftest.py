from uuid import UUID

import pytest
from psycopg_pool import AsyncConnectionPool

from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork


@pytest.fixture
def run_service(pool: AsyncConnectionPool) -> RunService:
    return RunService(lambda: PostgresRunUnitOfWork(pool))


@pytest.fixture
def project_service(pool: AsyncConnectionPool) -> ProjectService:
    return ProjectService(lambda: PostgresProjectUnitOfWork(pool))


@pytest.fixture
async def ada_id(pool: AsyncConnectionPool) -> UUID:
    async with PostgresAuthUnitOfWork(pool) as uow:
        user = await uow.auth_repo.get_or_create_user("ada@example.com")
        await uow.commit()

    return user.id


@pytest.fixture
async def chat_id(project_service: ProjectService, ada_id: UUID) -> UUID:
    """An empty chat of Ada."""

    project = await project_service.create_project(ada_id, "Attention")
    chat = await project_service.create_chat(ada_id, project.id, None)

    return chat.id
