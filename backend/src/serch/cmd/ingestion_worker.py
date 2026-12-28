import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import dramatiq
from psycopg_pool import AsyncConnectionPool

from serch.application.ingestion.service import IngestionService
from serch.cmd.knowledge import open_knowledge_service
from serch.config import FileStorageSettings, KnowledgeSettings, ModelSettings, Settings
from serch.infrastructure.parsing.docling import open_docling_document_parser
from serch.infrastructure.persistence.postgres.ingestion import PostgresIngestionUnitOfWork
from serch.infrastructure.queue.dramatiq import create_redis_broker, serve_ingestion_jobs
from serch.infrastructure.storage.s3 import open_s3_file_storage

settings = Settings()
storage_settings = FileStorageSettings()
knowledge_settings = KnowledgeSettings()
model_settings = ModelSettings()


@asynccontextmanager
async def open_ingestion_service() -> AsyncGenerator[IngestionService]:
    """Keep the connections of a worker open, and connect the classes that ingest documents."""

    async with (
        AsyncConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=settings.ingestion_database_pool_size,
            open=False,
            check=AsyncConnectionPool.check_connection,
        ) as pool,
        open_s3_file_storage(
            storage_settings.s3_endpoint_url,
            storage_settings.s3_region,
            storage_settings.s3_bucket,
            storage_settings.s3_access_key_id,
            storage_settings.s3_secret_access_key.get_secret_value(),
        ) as file_storage,
        open_knowledge_service(
            pool, model_settings, knowledge_settings, storage_settings
        ) as knowledge_service,
        open_docling_document_parser() as document_parser,
    ):
        yield IngestionService(
            unit_of_work=lambda: PostgresIngestionUnitOfWork(pool),
            file_storage=file_storage,
            document_parser=document_parser,
            knowledge_service=knowledge_service,
        )


logging.getLogger("psycopg.pool").setLevel(logging.WARNING)

broker = create_redis_broker(settings.redis_url)
serve_ingestion_jobs(broker, open_ingestion_service)
dramatiq.set_broker(broker)
