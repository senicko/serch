import asyncio
import sys
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from serch.application.knowledge.service import KnowledgeService
from serch.config import FileStorageSettings, KnowledgeSettings, ModelSettings, Settings
from serch.infrastructure.llm.embeddings import open_openrouter_embedder
from serch.infrastructure.persistence.lancedb.chunks import open_lance_chunk_index
from serch.infrastructure.persistence.postgres.knowledge import PostgresKnowledgeUnitOfWork


async def search(project_id: UUID, query: str) -> None:
    """Print the chunks of a project that match a query best."""

    settings = Settings()
    storage_settings = FileStorageSettings()
    model = KnowledgeSettings().model_embedding

    async with (
        AsyncConnectionPool(settings.database_url, min_size=1, max_size=1, open=False) as pool,
        open_openrouter_embedder(ModelSettings().openrouter_api_key, model) as embedder,
        open_lance_chunk_index(
            model,
            storage_settings.s3_endpoint_url,
            storage_settings.s3_region,
            storage_settings.s3_bucket,
            storage_settings.s3_access_key_id,
            storage_settings.s3_secret_access_key.get_secret_value(),
        ) as chunk_index,
    ):
        service = KnowledgeService(lambda: PostgresKnowledgeUnitOfWork(pool), embedder, chunk_index)

        for found in await service.search_chunks(project_id, query, limit=5):
            chunk = found.chunk
            pages = sorted({region.page_number for region in chunk.regions})

            print(f"\n{found.file_name}, page {', '.join(map(str, pages))}")
            print(" > ".join(chunk.headings))
            print(chunk.text[:400])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('usage: uv run scripts/search.py <project ID> "<question>"')

    asyncio.run(search(UUID(sys.argv[1]), sys.argv[2]))
