import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import dramatiq
from psycopg_pool import AsyncConnectionPool

from serch.agents.chat_titles import ChatTitleWriter
from serch.agents.executor import LangGraphRunExecutor
from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.cmd.knowledge import open_knowledge_service
from serch.config import FileStorageSettings, KnowledgeSettings, ModelSettings, Settings
from serch.infrastructure.llm.openrouter import create_chat_model
from serch.infrastructure.persistence.postgres.checkpoints import open_checkpointer
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from serch.infrastructure.persistence.redis.event_log import (
    RedisEventLog,
    create_event_log_client,
)
from serch.infrastructure.queue.dramatiq import (
    ChatJobExecutors,
    create_redis_broker,
    serve_chat_jobs,
)

settings = Settings()
model_settings = ModelSettings()
knowledge_settings = KnowledgeSettings()
storage_settings = FileStorageSettings()


@asynccontextmanager
async def open_chat_job_executors() -> AsyncGenerator[ChatJobExecutors]:
    """Keep the connections of a worker open, and connect the classes that do its jobs."""

    async with (
        AsyncConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=settings.worker_database_pool_size,
            open=False,
            check=AsyncConnectionPool.check_connection,
        ) as pool,
        open_checkpointer(
            settings.database_url,
            settings.worker_checkpoint_pool_size,
        ) as checkpointer,
        create_event_log_client(settings.redis_url) as event_log_client,
        open_knowledge_service(
            pool, model_settings, knowledge_settings, storage_settings
        ) as knowledge_service,
    ):
        api_key = model_settings.openrouter_api_key

        yield ChatJobExecutors(
            run_executor=LangGraphRunExecutor(
                run_service=RunService(lambda: PostgresRunUnitOfWork(pool)),
                event_log=RedisEventLog(event_log_client),
                model=create_chat_model(api_key, model_settings.model_chat),
                checkpointer=checkpointer,
                knowledge_service=knowledge_service,
            ),
            chat_title_writer=ChatTitleWriter(
                project_service=ProjectService(lambda: PostgresProjectUnitOfWork(pool)),
                model=create_chat_model(api_key, model_settings.model_title),
            ),
        )


logging.getLogger("psycopg.pool").setLevel(logging.WARNING)

broker = create_redis_broker(settings.redis_url)
serve_chat_jobs(broker, open_chat_job_executors)
dramatiq.set_broker(broker)
