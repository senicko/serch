from collections.abc import AsyncGenerator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis

from serch.application.auth.service import AuthService
from serch.application.documents.service import DocumentService
from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.application.runs.streaming import RunStreamService
from serch.config import FileStorageSettings, Settings
from serch.infrastructure.email.smtp import SmtpMailer
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork
from serch.infrastructure.persistence.postgres.documents import PostgresDocumentUnitOfWork
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from serch.infrastructure.persistence.redis.event_log import RedisEventLog, create_event_log_client
from serch.infrastructure.storage.s3 import S3FileStorage, open_s3_file_storage


@lru_cache
def load_settings() -> Settings:
    """Read the settings on the first call, then return the same ones."""

    return Settings()


async def get_settings() -> Settings:
    """Return the settings to a route or another dependency."""

    return load_settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]


async def open_pool(
    settings: Annotated[Settings, Depends(get_settings, scope="lifespan")],
) -> AsyncGenerator[AsyncConnectionPool]:
    """
    Keep a database pool open while the app runs, even if the database is unavailable at the start.
    """

    async with AsyncConnectionPool(
        settings.database_url,
        min_size=1,
        max_size=settings.app_database_pool_size,
        open=False,
        check=AsyncConnectionPool.check_connection,
    ) as pool:
        yield pool


PoolDep = Annotated[AsyncConnectionPool, Depends(open_pool, scope="lifespan")]


async def open_redis(
    settings: Annotated[Settings, Depends(get_settings, scope="lifespan")],
) -> AsyncGenerator[Redis]:
    """Keep a Redis client open while the app runs, even if Redis is unavailable at the start."""

    async with create_event_log_client(settings.redis_url) as redis:
        yield redis


RedisDep = Annotated[Redis, Depends(open_redis, scope="lifespan")]


async def open_file_storage() -> AsyncGenerator[S3FileStorage]:
    """Keep the file storage open while the app runs, even if it is unavailable at the start."""

    settings = FileStorageSettings()

    async with open_s3_file_storage(
        settings.s3_endpoint_url,
        settings.s3_region,
        settings.s3_bucket,
        settings.s3_access_key_id,
        settings.s3_secret_access_key.get_secret_value(),
    ) as file_storage:
        yield file_storage


FileStorageDep = Annotated[S3FileStorage, Depends(open_file_storage, scope="lifespan")]


async def get_auth_service(settings: SettingsDep, pool: PoolDep) -> AuthService:
    return AuthService(
        unit_of_work=lambda: PostgresAuthUnitOfWork(pool),
        mailer=SmtpMailer(settings.smtp_host, settings.smtp_port, settings.mail_from),
        secret_key=settings.secret_key.get_secret_value(),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_project_service(pool: PoolDep) -> ProjectService:
    return ProjectService(lambda: PostgresProjectUnitOfWork(pool))


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]


async def get_document_service(pool: PoolDep, file_storage: FileStorageDep) -> DocumentService:
    return DocumentService(lambda: PostgresDocumentUnitOfWork(pool), file_storage)


DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]


async def get_run_service(pool: PoolDep) -> RunService:
    return RunService(lambda: PostgresRunUnitOfWork(pool))


RunServiceDep = Annotated[RunService, Depends(get_run_service)]


async def get_run_stream_service(pool: PoolDep, redis: RedisDep) -> RunStreamService:
    return RunStreamService(lambda: PostgresRunUnitOfWork(pool), RedisEventLog(redis))


RunStreamServiceDep = Annotated[RunStreamService, Depends(get_run_stream_service)]
