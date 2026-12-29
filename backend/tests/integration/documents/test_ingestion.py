import asyncio
import json
from collections.abc import Callable
from datetime import timedelta
from unittest.mock import Mock, create_autospec
from uuid import UUID

import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool

from serch.application.files.ports import FileStorage
from serch.application.ingestion.ports import DocumentParser
from serch.application.ingestion.service import IngestionService
from serch.application.ingestion.sweeper import IngestionSweeperService
from serch.application.knowledge.ports import Embedder
from serch.application.knowledge.service import KnowledgeService
from serch.domain.files.errors import FileStorageUnavailableError
from serch.domain.ingestion.errors import ParsingTimedOutError, UnreadableDocumentError
from serch.domain.ingestion.models import Chunk, ParsedDocument, Region
from serch.domain.knowledge.errors import EmbedderUnavailableError
from serch.infrastructure.persistence.lancedb.chunks import LanceChunkIndex
from serch.infrastructure.persistence.postgres.ingestion import PostgresIngestionUnitOfWork
from serch.infrastructure.persistence.postgres.knowledge import PostgresKnowledgeUnitOfWork
from serch.infrastructure.storage.s3 import S3FileStorage
from tests.integration.support.documents import (
    age_ingestion,
    read_ingestion,
    send_file,
    start_upload,
    upload_document,
)
from tests.integration.support.runs import read_outbox

PDF = b"%PDF-1.7 attention"
PARSED = ParsedDocument(
    b'{"texts": []}',
    [Chunk(0, ["1. Näive"], "Attention", [Region(1, 0.1, 0.2, 0.3, 0.4)], False)],
)


@pytest.fixture
async def document_id(ada: AsyncClient, project_id: str) -> UUID:
    """A queued document whose first job is in the outbox."""

    return UUID(await upload_document(ada, project_id, PDF))


@pytest.fixture
def document_parser() -> Mock:
    """Mock `DocumentParser` that reads one chunk from every file."""

    document_parser = create_autospec(DocumentParser, instance=True)
    document_parser.parse.return_value = PARSED
    return document_parser


@pytest.fixture
def embedder() -> Mock:
    """Mock `Embedder` that gives every text the same vector."""

    embedder = create_autospec(Embedder, instance=True)
    embedder.embed.side_effect = lambda texts: [[1.0] for _ in texts]
    return embedder


@pytest.fixture
def knowledge_service(
    pool: AsyncConnectionPool, embedder: Mock, chunk_index: LanceChunkIndex
) -> KnowledgeService:
    return KnowledgeService(lambda: PostgresKnowledgeUnitOfWork(pool), embedder, chunk_index)


@pytest.fixture
def create_ingestion_service(
    pool: AsyncConnectionPool, document_parser: Mock, knowledge_service: KnowledgeService
) -> Callable[[FileStorage], IngestionService]:
    return lambda file_storage: IngestionService(
        lambda: PostgresIngestionUnitOfWork(pool), file_storage, document_parser, knowledge_service
    )


@pytest.fixture
def ingestion_service(
    create_ingestion_service: Callable[[FileStorage], IngestionService],
    file_storage: S3FileStorage,
) -> IngestionService:
    return create_ingestion_service(file_storage)


@pytest.fixture
def ingestion_sweeper_service(pool: AsyncConnectionPool) -> IngestionSweeperService:
    return IngestionSweeperService(lambda: PostgresIngestionUnitOfWork(pool))


async def test_finished_upload_adds_one_job_even_if_reported_twice_at_once(
    ada: AsyncClient, pool: AsyncConnectionPool, project_id: str
) -> None:
    started = (await start_upload(ada, project_id, PDF)).json()
    document_id = started["document"]["id"]
    await send_file(started["upload"], PDF)

    path = f"/documents/{document_id}/complete"
    responses = await asyncio.gather(*[ada.post(path) for _ in range(4)])

    assert {response.status_code for response in responses} == {202}
    assert await read_outbox(pool) == [("ingestion", {"document_id": document_id})]


async def test_document_is_read_once_even_if_its_job_arrives_twice(
    ingestion_service: IngestionService,
    knowledge_service: KnowledgeService,
    document_parser: Mock,
    file_storage: S3FileStorage,
    pool: AsyncConnectionPool,
    project_id: str,
    document_id: UUID,
) -> None:
    await asyncio.gather(*[ingestion_service.ingest_document(document_id) for _ in range(2)])
    await ingestion_service.ingest_document(document_id)

    document_parser.parse.assert_awaited_once_with(PDF)
    assert await read_ingestion(pool, document_id) == ("searchable", None, 1)
    assert await file_storage.read(f"documents/{document_id}/parsed.json") == PARSED.content

    chunks = json.loads(await file_storage.read(f"documents/{document_id}/chunks.json"))
    assert chunks == [
        {
            "position": 0,
            "headings": ["1. Näive"],
            "text": "Attention",
            "regions": [{"page_number": 1, "left": 0.1, "top": 0.2, "right": 0.3, "bottom": 0.4}],
            "is_bibliography": False,
        }
    ]

    [found] = await knowledge_service.search_chunks(UUID(project_id), "attention", limit=5)
    assert (found.document_id, found.file_name) == (document_id, "paper.pdf")
    assert found.chunk == PARSED.chunks[0]


@pytest.mark.parametrize(
    ("outcome", "error_code"),
    [
        (UnreadableDocumentError, "unreadable-document"),
        (ParsingTimedOutError, "parsing-timed-out"),
        ([ParsedDocument(b"{}", [])], "no-text"),
    ],
)
async def test_document_that_cannot_be_read_fails_with_the_reason(
    ingestion_service: IngestionService,
    document_parser: Mock,
    ada: AsyncClient,
    project_id: str,
    document_id: UUID,
    outcome: object,
    error_code: str,
) -> None:
    document_parser.parse.side_effect = outcome
    await ingestion_service.ingest_document(document_id)

    [document] = (await ada.get(f"/projects/{project_id}/documents")).json()["documents"]
    assert (document["status"], document["error_code"]) == ("failed", error_code)


async def test_document_waits_while_the_file_storage_is_unavailable(
    create_ingestion_service: Callable[[FileStorage], IngestionService],
    ingestion_sweeper_service: IngestionSweeperService,
    pool: AsyncConnectionPool,
    document_id: UUID,
) -> None:
    file_storage = create_autospec(FileStorage, instance=True)
    file_storage.read.side_effect = FileStorageUnavailableError
    await create_ingestion_service(file_storage).ingest_document(document_id)
    assert await read_ingestion(pool, document_id) == ("queued", None, 1)

    await age_ingestion(pool, document_id, timedelta(minutes=4))
    await ingestion_sweeper_service.sweep_documents()
    assert len(await read_outbox(pool)) == 1

    await age_ingestion(pool, document_id, timedelta(minutes=2))
    await ingestion_sweeper_service.sweep_documents()
    assert len(await read_outbox(pool)) == 2


async def test_document_is_not_parsed_again_after_the_embedder_was_unavailable(
    ingestion_service: IngestionService,
    document_parser: Mock,
    embedder: Mock,
    pool: AsyncConnectionPool,
    document_id: UUID,
) -> None:
    embedder.embed.side_effect = [EmbedderUnavailableError, [[1.0]]]

    await ingestion_service.ingest_document(document_id)
    assert await read_ingestion(pool, document_id) == ("queued", None, 1)

    await ingestion_service.ingest_document(document_id)
    assert await read_ingestion(pool, document_id) == ("searchable", None, 2)
    document_parser.parse.assert_awaited_once()


async def test_stopped_worker_hands_its_document_over_at_once(
    ingestion_service: IngestionService,
    document_parser: Mock,
    pool: AsyncConnectionPool,
    document_id: UUID,
) -> None:
    is_parsing = asyncio.Event()

    async def parse_forever(_: bytes) -> ParsedDocument:
        is_parsing.set()
        await asyncio.Event().wait()
        return PARSED

    document_parser.parse.side_effect = parse_forever
    task = asyncio.create_task(ingestion_service.ingest_document(document_id))
    await is_parsing.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert await read_ingestion(pool, document_id) == ("queued", None, 1)
    assert len(await read_outbox(pool)) == 2


async def test_worker_that_lost_its_document_cannot_change_it(
    ingestion_service: IngestionService,
    ingestion_sweeper_service: IngestionSweeperService,
    document_parser: Mock,
    pool: AsyncConnectionPool,
    document_id: UUID,
) -> None:
    async def lose_document(_: bytes) -> ParsedDocument:
        await age_ingestion(pool, document_id, timedelta(seconds=61))
        await ingestion_sweeper_service.sweep_documents()

        async with PostgresIngestionUnitOfWork(pool) as uow:
            assert await uow.ingestion_repo.claim_document(document_id, timedelta(minutes=1))
            await uow.commit()

        return PARSED

    document_parser.parse.side_effect = lose_document
    await ingestion_service.ingest_document(document_id)

    assert await read_ingestion(pool, document_id) == ("processing", None, 2)


async def test_document_fails_after_three_workers_have_died(
    ingestion_sweeper_service: IngestionSweeperService,
    pool: AsyncConnectionPool,
    document_id: UUID,
) -> None:
    for attempt in (1, 2, 3):
        async with PostgresIngestionUnitOfWork(pool) as uow:
            assert await uow.ingestion_repo.claim_document(document_id, timedelta(minutes=1))
            await uow.commit()

        await ingestion_sweeper_service.sweep_documents()
        assert await read_ingestion(pool, document_id) == ("processing", None, attempt)

        await age_ingestion(pool, document_id, timedelta(seconds=61))
        await ingestion_sweeper_service.sweep_documents()

    assert await read_ingestion(pool, document_id) == ("failed", "too-many-attempts", 3)
    assert len(await read_outbox(pool)) == 3
