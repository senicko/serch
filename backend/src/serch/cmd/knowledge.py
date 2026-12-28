from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from psycopg_pool import AsyncConnectionPool

from serch.application.knowledge.service import KnowledgeService
from serch.config import FileStorageSettings, KnowledgeSettings, ModelSettings
from serch.infrastructure.llm.embeddings import open_openrouter_embedder
from serch.infrastructure.persistence.lancedb.chunks import open_lance_chunk_index
from serch.infrastructure.persistence.postgres.knowledge import PostgresKnowledgeUnitOfWork


@asynccontextmanager
async def open_knowledge_service(
    pool: AsyncConnectionPool,
    model_settings: ModelSettings,
    knowledge_settings: KnowledgeSettings,
    storage_settings: FileStorageSettings,
) -> AsyncGenerator[KnowledgeService]:
    """Keep the connections open that are needed to index and search documents."""

    async with (
        open_openrouter_embedder(
            model_settings.openrouter_api_key, knowledge_settings.model_embedding
        ) as embedder,
        open_lance_chunk_index(
            knowledge_settings.model_embedding,
            storage_settings.s3_endpoint_url,
            storage_settings.s3_region,
            storage_settings.s3_bucket,
            storage_settings.s3_access_key_id,
            storage_settings.s3_secret_access_key.get_secret_value(),
        ) as chunk_index,
    ):
        yield KnowledgeService(
            unit_of_work=lambda: PostgresKnowledgeUnitOfWork(pool),
            embedder=embedder,
            chunk_index=chunk_index,
        )
