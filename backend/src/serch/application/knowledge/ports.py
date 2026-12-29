from collections.abc import Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.domain.ingestion.models import Chunk
from serch.domain.projects.models import Document


class Embedder(Protocol):
    """Turns texts into vectors that are close to each other if the texts mean similar things."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """
        Return one vector for each text, in the same order.

        Raises:
            EmbedderUnavailableError: The texts cannot be embedded at the moment.
        """
        ...


@dataclass(frozen=True)
class IndexedChunk:
    """A chunk in the index, with the ID of its document."""

    document_id: UUID
    chunk: Chunk


class ChunkIndex(Protocol):
    """The chunks of all documents, arranged for searching."""

    async def save_chunks(
        self, document_id: UUID, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        """
        Store the chunks of a document in place of those it had before.

        Args:
            document_id: The document that contains the chunks.
            chunks: All chunks of the document.
            vectors: The embedding of each chunk, in the same order.
        """
        ...

    async def search_chunks(
        self, document_ids: Sequence[UUID], query: str, vector: Sequence[float], limit: int
    ) -> list[IndexedChunk]:
        """
        Find the chunks that match a query by their words or their meaning, without bibliographies.

        Args:
            document_ids: The documents to search.
            query: The words to look for.
            vector: The embedding of the query.
            limit: The most chunks to return.

        Returns:
            The chunks, the best match first.
        """
        ...

    async def read_chunks(
        self, document_id: UUID, start: int = 0, limit: int | None = None
    ) -> list[Chunk]:
        """
        Return consecutive chunks of a document in reading order, including bibliographies.

        Args:
            document_id: The document to read.
            start: Position of the first chunk.
            limit: The most chunks to return, or None for all.
        """
        ...

    async def delete_chunks(self, document_ids: Sequence[UUID]) -> None:
        """Delete all chunks of these documents."""
        ...


class SearchableDocumentRepo(Protocol):
    """Reads which documents can be searched."""

    async def list_searchable_documents(self, project_id: UUID) -> list[Document]:
        """Return the documents of a project whose chunks are in the index, sorted by name."""
        ...


class KnowledgeUnitOfWork(Protocol):
    """Transaction for reading what is needed to search."""

    @property
    def document_repo(self) -> SearchableDocumentRepo: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
