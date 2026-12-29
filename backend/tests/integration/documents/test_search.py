import asyncio
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool

from serch.application.knowledge.service import KnowledgeService
from serch.domain.ingestion.models import Chunk, Region
from serch.domain.knowledge.models import Section
from serch.domain.projects.errors import DocumentNotFoundError
from serch.infrastructure.persistence.lancedb.chunks import LanceChunkIndex
from serch.infrastructure.persistence.postgres.knowledge import PostgresKnowledgeUnitOfWork
from tests.integration.support.projects import insert_document

VECTORS = {
    "bird": [1.0, 0.0, 0.0],
    "sparrow": [0.9, 0.1, 0.0],
    "engine": [0.0, 1.0, 0.0],
}
"""Which words mean similar things in these tests."""

ENGINES = [f"An engine of type {number}" for number in range(12)]
"""Chunks that compete with the one that a search should find."""


class WordEmbedder:
    """Embeds a text by the first word that it knows."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [
            next((vector for word, vector in VECTORS.items() if word in text), [0.0, 0.0, 1.0])
            for text in texts
        ]


def create_chunks(*texts: str) -> list[Chunk]:
    return [Chunk(position, [], text, [], False) for position, text in enumerate(texts)]


@pytest.fixture
def knowledge_service(pool: AsyncConnectionPool, chunk_index: LanceChunkIndex) -> KnowledgeService:
    return KnowledgeService(lambda: PostgresKnowledgeUnitOfWork(pool), WordEmbedder(), chunk_index)


async def add_document(
    pool: AsyncConnectionPool, project_id: str, status: str = "searchable"
) -> UUID:
    return await insert_document(pool, project_id, f"{uuid4()}.pdf", datetime.now(UTC), status)


async def search(
    service: KnowledgeService, project_id: str, query: str, limit: int = 9
) -> list[str]:
    """Return the texts of the found chunks."""

    found_chunks = await service.search_chunks(UUID(project_id), query, limit)
    return [found.chunk.text for found in found_chunks]


async def test_chunks_are_found_by_meaning_and_by_exact_words(
    knowledge_service: KnowledgeService, pool: AsyncConnectionPool, project_id: str
) -> None:
    document_id = await add_document(pool, project_id)
    chunks = create_chunks(*ENGINES, "A small sparrow", "The engine DINOv2-g")
    await knowledge_service.index_chunks(document_id, chunks)

    assert await search(knowledge_service, project_id, "bird", limit=1) == ["A small sparrow"]
    assert "The engine DINOv2-g" in await search(knowledge_service, project_id, "DINOv2", limit=2)
    assert len(await search(knowledge_service, project_id, "engine", limit=3)) == 3


async def test_headings_are_searched_but_bibliographies_are_not(
    knowledge_service: KnowledgeService, pool: AsyncConnectionPool, project_id: str
) -> None:
    document_id = await add_document(pool, project_id)
    chunks = [
        *create_chunks(*ENGINES),
        Chunk(20, ["2. The sparrow"], "It sings.", [], is_bibliography=False),
        Chunk(21, ["3. DINOv2"], "Another engine.", [], is_bibliography=False),
        Chunk(22, ["References"], "A bird called DINOv2, 1843.", [], is_bibliography=True),
    ]
    await knowledge_service.index_chunks(document_id, chunks)

    assert await search(knowledge_service, project_id, "bird", limit=1) == ["It sings."]

    texts = await search(knowledge_service, project_id, "DINOv2", limit=2)
    assert "Another engine." in texts
    assert "A bird called DINOv2, 1843." not in texts


async def test_only_finished_documents_of_the_project_are_searched(
    knowledge_service: KnowledgeService,
    pool: AsyncConnectionPool,
    ada: AsyncClient,
    project_id: str,
) -> None:
    created = await ada.post("/projects", json={"name": "Other"})
    other_project_id = created.json()["project"]["id"]

    for text, project, status in (
        ("A bird here", project_id, "searchable"),
        ("A bird in work", project_id, "queued"),
        ("A bird elsewhere", other_project_id, "searchable"),
    ):
        document_id = await add_document(pool, project, status=status)
        await knowledge_service.index_chunks(document_id, create_chunks(text))

    assert await search(knowledge_service, project_id, "bird") == ["A bird here"]


async def test_indexing_a_document_again_replaces_only_its_own_chunks(
    knowledge_service: KnowledgeService, pool: AsyncConnectionPool, project_id: str
) -> None:
    first_id = await add_document(pool, project_id)
    second_id = await add_document(pool, project_id)
    await knowledge_service.index_chunks(first_id, create_chunks("Old bird", "Older bird"))
    await knowledge_service.index_chunks(second_id, create_chunks("Other bird", "Last bird"))
    await knowledge_service.index_chunks(first_id, create_chunks("New bird"))

    texts = await search(knowledge_service, project_id, "bird")
    assert sorted(texts) == ["Last bird", "New bird", "Other bird"]


async def test_first_documents_can_be_indexed_by_several_workers_at_once(
    chunk_index: LanceChunkIndex,
) -> None:
    def create_worker() -> LanceChunkIndex:
        return LanceChunkIndex(
            chunk_index._uri, chunk_index._storage_options, chunk_index._table_name
        )

    workers = [create_worker() for _ in range(4)]
    document_ids = [uuid4() for _ in workers]
    chunks = create_chunks("A bird")

    await asyncio.gather(
        *[
            worker.save_chunks(document_id, chunks, [[1.0]])
            for worker, document_id in zip(workers, document_ids, strict=True)
        ]
    )

    for worker in workers:
        worker.close()

    found_chunks = await chunk_index.search_chunks(document_ids, "bird", [1.0], 9)
    assert {found.document_id for found in found_chunks} == set(document_ids)


async def test_search_can_be_limited_to_one_document(
    knowledge_service: KnowledgeService, pool: AsyncConnectionPool, project_id: str
) -> None:
    first_id = await add_document(pool, project_id)
    second_id = await add_document(pool, project_id)
    await knowledge_service.index_chunks(first_id, create_chunks("A bird here"))
    await knowledge_service.index_chunks(second_id, create_chunks("A bird there"))

    found_chunks = await knowledge_service.search_chunks(UUID(project_id), "bird", 9, second_id)
    assert [found.chunk.text for found in found_chunks] == ["A bird there"]


async def test_document_is_read_piece_by_piece_in_its_order(
    knowledge_service: KnowledgeService, pool: AsyncConnectionPool, project_id: str
) -> None:
    document_id = await add_document(pool, project_id)
    other_id = await add_document(pool, project_id)
    chunks = [replace(chunk, is_bibliography=True) for chunk in create_chunks(*ENGINES)]
    await knowledge_service.index_chunks(document_id, chunks[::-1])
    await knowledge_service.index_chunks(other_id, create_chunks(*["A bird"] * 12))

    first = await knowledge_service.read_document(UUID(project_id), document_id, 1, 8)
    last = await knowledge_service.read_document(UUID(project_id), document_id, 9, 3)
    after = await knowledge_service.read_document(UUID(project_id), document_id, 12, 3)

    assert (first.chunks, first.next_position) == (chunks[1:9], 9)
    assert (last.chunks, last.next_position) == (chunks[9:], None)
    assert (after.chunks, after.next_position) == ([], None)


async def test_outline_shows_where_each_section_starts(
    knowledge_service: KnowledgeService, pool: AsyncConnectionPool, project_id: str
) -> None:
    document_id = await add_document(pool, project_id)
    headings = [["1. Birds"], ["1. Birds"], ["1. Birds", "1.1. Sparrows"], ["2. Engines"]]
    chunks = [
        Chunk(position, path, "Text", [Region(position + 1, 0, 0, 1, 1)], False)
        for position, path in enumerate(headings)
    ]
    await knowledge_service.index_chunks(document_id, chunks)

    outline = await knowledge_service.get_document_outline(UUID(project_id), document_id)
    assert outline.sections == [
        Section(["1. Birds"], 0, 1),
        Section(["1. Birds", "1.1. Sparrows"], 2, 3),
        Section(["2. Engines"], 3, 4),
    ]


async def test_documents_of_other_projects_and_unfinished_ones_cannot_be_read(
    knowledge_service: KnowledgeService,
    pool: AsyncConnectionPool,
    ada: AsyncClient,
    project_id: str,
) -> None:
    created = await ada.post("/projects", json={"name": "Other"})
    other_project_id = created.json()["project"]["id"]
    project = UUID(project_id)
    readable_id = await add_document(pool, project_id)
    await knowledge_service.index_chunks(readable_id, create_chunks("A bird"))

    for owner_id, status in ((other_project_id, "searchable"), (project_id, "queued")):
        document_id = await add_document(pool, owner_id, status=status)
        await knowledge_service.index_chunks(document_id, create_chunks("A bird"))

        with pytest.raises(DocumentNotFoundError):
            await knowledge_service.read_document(project, document_id, 0, 9)

        with pytest.raises(DocumentNotFoundError):
            await knowledge_service.get_document_outline(project, document_id)

        with pytest.raises(DocumentNotFoundError):
            await knowledge_service.search_chunks(project, "bird", 9, document_id)
