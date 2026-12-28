import asyncio
import logging
import re
from collections.abc import AsyncGenerator, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import timedelta
from typing import Any
from uuid import UUID

import lancedb
import pyarrow as pa
from lancedb import AsyncConnection, AsyncTable
from lancedb.index import FTS, BTree
from pydantic import TypeAdapter

from serch.application.knowledge.ports import IndexedChunk
from serch.domain.ingestion.models import Chunk

CANDIDATES_PER_RESULT = 4
"""How many chunks each kind of search finds for every chunk that is returned."""

RANK_OFFSET = 60
"""Makes the first ranks count almost the same. This is the usual value for rank fusion."""

OLD_VERSION_LIFETIME = timedelta(days=1)
"""How long deleted chunks may stay in the files of the table, for searches still under way."""

CHUNK_COLUMNS = ["document_id", "position", "headings", "text", "regions", "is_bibliography"]

CHUNK_ADAPTER = TypeAdapter(Chunk)

logger = logging.getLogger(__name__)


class LanceChunkIndex:
    """
    Chunk index in one LanceDB table.

    It connects when it is first used. The table is created with the first chunks.
    """

    def __init__(self, uri: str, storage_options: Mapping[str, str], table_name: str) -> None:
        """
        Choose the table.

        Args:
            uri: Where the database is, such as `s3://<bucket>/lancedb`.
            storage_options: Settings for the connection to S3, with LanceDB's names.
            table_name: Name of the table. Vectors of different models need different tables.
        """

        self._uri = uri
        self._storage_options = dict(storage_options)
        self._table_name = table_name
        self._lock = asyncio.Lock()
        self._connection: AsyncConnection | None = None
        self._table: AsyncTable | None = None

    async def save_chunks(
        self, document_id: UUID, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        schema = create_schema(dimensions=len(vectors[0]))
        table = await self._open_or_create_table(schema)

        rows = [
            {
                **asdict(chunk),
                "document_id": str(document_id),
                "searchable_text": chunk.searchable_text,
                "vector": vector,
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]

        await (
            table.merge_insert(["document_id", "position"])
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .when_not_matched_by_source_delete(match_documents([document_id]))
            .execute(pa.Table.from_pylist(rows, schema=schema))
        )

        try:
            await table.optimize(cleanup_older_than=OLD_VERSION_LIFETIME)
        except Exception:
            logger.exception("The chunk index could not be optimized, so searches may be slower")

    async def search_chunks(
        self, document_ids: Sequence[UUID], query: str, vector: Sequence[float], limit: int
    ) -> list[IndexedChunk]:
        table = await self._find_table()
        if table is None or not document_ids:
            return []

        condition = f"NOT is_bibliography AND {match_documents(document_ids)}"
        candidate_count = limit * CANDIDATES_PER_RESULT

        rankings = await asyncio.gather(
            table.query()
            .where(condition)
            .nearest_to(list(vector))
            .distance_type("cosine")
            .select([*CHUNK_COLUMNS, "_distance"])
            .limit(candidate_count)
            .to_list(),
            table.query()
            .where(condition)
            .nearest_to_text(query, columns=["searchable_text"])
            .select([*CHUNK_COLUMNS, "_score"])
            .limit(candidate_count)
            .to_list(),
        )

        return [
            IndexedChunk(UUID(row["document_id"]), CHUNK_ADAPTER.validate_python(row))
            for row in fuse_rankings(rankings)[:limit]
        ]

    async def read_chunks(
        self, document_id: UUID, start: int = 0, limit: int | None = None
    ) -> list[Chunk]:
        table = await self._find_table()
        if table is None:
            return []

        condition = f"{match_documents([document_id])} AND position >= {start}"

        if limit is not None:
            condition += f" AND position < {start + limit}"

        rows = await table.query().where(condition).select(CHUNK_COLUMNS).to_list()
        chunks = [CHUNK_ADAPTER.validate_python(row) for row in rows]

        return sorted(chunks, key=lambda chunk: chunk.position)

    async def delete_chunks(self, document_ids: Sequence[UUID]) -> None:
        table = await self._find_table()

        if table is not None and document_ids:
            await table.delete(match_documents(document_ids))

    def close(self) -> None:
        """Close the connection, if there is one."""

        if self._connection is not None:
            self._connection.close()

    async def _find_table(self) -> AsyncTable | None:
        """Open the table, or return None if no chunk was ever saved."""

        async with self._lock:
            if self._table is None:
                connection = await self._connect()

                if await connection.table_exists([self._table_name]):
                    self._table = await connection.open_table(self._table_name)

            return self._table

    async def _open_or_create_table(self, schema: pa.Schema) -> AsyncTable:
        """Open the table and make sure that it and its indexes exist."""

        table = await self._find_table()

        if table is None:
            connection = await self._connect()
            table = await connection.create_table(self._table_name, schema=schema, exist_ok=True)

        await create_missing_index(table, "document_id", BTree())
        await create_missing_index(table, "searchable_text", FTS())

        return table

    async def _connect(self) -> AsyncConnection:
        if self._connection is None:
            self._connection = await lancedb.connect_async(
                self._uri,
                storage_options=self._storage_options,
                read_consistency_interval=timedelta(0),
            )

        return self._connection


@asynccontextmanager
async def open_lance_chunk_index(
    embedding_model: str,
    endpoint_url: str | None,
    region: str,
    bucket: str,
    access_key_id: str,
    secret_access_key: str,
) -> AsyncGenerator[LanceChunkIndex]:
    """
    Keep a chunk index open that is stored in S3, next to the files of the documents.

    Args:
        embedding_model: Name of the model whose vectors are stored. Each model has its own table.
        endpoint_url: Address of a server that is compatible with S3, or None for AWS itself.
        region: AWS region of the bucket.
        bucket: Name of the bucket, which must exist.
        access_key_id: Public part of the credentials.
        secret_access_key: Secret part of the credentials.
    """

    storage_options = {
        "aws_access_key_id": access_key_id,
        "aws_secret_access_key": secret_access_key,
        "aws_region": region,
    }

    if endpoint_url is not None:
        storage_options["aws_endpoint"] = endpoint_url
        storage_options["allow_http"] = str(endpoint_url.startswith("http://")).lower()

    table_name = "chunks-" + re.sub(r"[^a-z0-9.]+", "-", embedding_model.lower())
    chunk_index = LanceChunkIndex(f"s3://{bucket}/lancedb", storage_options, table_name)

    try:
        yield chunk_index
    finally:
        chunk_index.close()


def create_schema(dimensions: int) -> pa.Schema:
    """Describe the columns of the table, for vectors with this many numbers."""

    region = pa.struct(
        [
            ("page_number", pa.int32()),
            ("left", pa.float64()),
            ("top", pa.float64()),
            ("right", pa.float64()),
            ("bottom", pa.float64()),
        ]
    )

    return pa.schema(
        [
            ("document_id", pa.string()),
            ("position", pa.int32()),
            ("headings", pa.list_(pa.string())),
            ("text", pa.string()),
            ("regions", pa.list_(region)),
            ("is_bibliography", pa.bool_()),
            ("searchable_text", pa.string()),
            ("vector", pa.list_(pa.float32(), dimensions)),
        ]
    )


async def create_missing_index(table: AsyncTable, column: str, config: BTree | FTS) -> None:
    """Create the index of a column, unless it exists or another worker is faster."""

    name = f"{column}_idx"

    async def is_indexed() -> bool:
        return any(index.name == name for index in await table.list_indices())

    if await is_indexed():
        return

    try:
        await table.create_index(column, config=config, name=name, replace=False)
    except RuntimeError:
        if not await is_indexed():
            raise


def match_documents(document_ids: Sequence[UUID]) -> str:
    """Return the SQL condition for the chunks of these documents."""

    return f"document_id IN ({', '.join(f"'{document_id}'" for document_id in document_ids)})"


def fuse_rankings(rankings: Sequence[Sequence[dict[str, Any]]]) -> list[dict[str, Any]]:
    """
    Combine several rankings of chunks into one with reciprocal rank fusion.

    Returns:
        Every chunk once. Those that rank high in several rankings come first.
    """

    rows: dict[tuple[str, int], dict[str, Any]] = {}
    scores: dict[tuple[str, int], float] = {}

    for ranking in rankings:
        for rank, row in enumerate(ranking, start=1):
            key = (row["document_id"], row["position"])
            rows[key] = row
            scores[key] = scores.get(key, 0) + 1 / (RANK_OFFSET + rank)

    return [rows[key] for key in sorted(scores, key=lambda key: scores[key], reverse=True)]
