import asyncio
import sys
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from serch.cmd.knowledge import open_knowledge_service
from serch.config import FileStorageSettings, KnowledgeSettings, ModelSettings, Settings


async def search(project_id: UUID, query: str) -> None:
    """Print the chunks of a project that match a query best."""

    async with (
        AsyncConnectionPool(Settings().database_url, min_size=1, max_size=1, open=False) as pool,
        open_knowledge_service(
            pool, ModelSettings(), KnowledgeSettings(), FileStorageSettings()
        ) as knowledge_service,
    ):
        for found in await knowledge_service.search_chunks(project_id, query, limit=5):
            chunk = found.chunk

            print(f"\n{found.file_name}, page {', '.join(map(str, chunk.page_numbers))}")
            print(" > ".join(chunk.headings))
            print(chunk.text[:400])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('usage: uv run scripts/search.py <project ID> "<question>"')

    asyncio.run(search(UUID(sys.argv[1]), sys.argv[2]))
