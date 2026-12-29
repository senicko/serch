from collections.abc import Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

from serch.application.knowledge.ports import ChunkIndex, Embedder, KnowledgeUnitOfWork
from serch.domain.ingestion.models import Chunk
from serch.domain.knowledge.models import FoundChunk


@dataclass(frozen=True)
class KnowledgeService:
    """Makes documents searchable and finds the chunks that match a query."""

    unit_of_work: Callable[[], KnowledgeUnitOfWork]
    embedder: Embedder
    chunk_index: ChunkIndex

    async def index_chunks(self, document_id: UUID, chunks: Sequence[Chunk]) -> None:
        """
        Embed all chunks of a document and store them for searching.

        Raises:
            EmbedderUnavailableError: The chunks cannot be embedded at the moment.
        """

        vectors = await self.embedder.embed([chunk.searchable_text for chunk in chunks])
        await self.chunk_index.save_chunks(document_id, chunks, vectors)

    async def search_chunks(self, project_id: UUID, query: str, limit: int) -> list[FoundChunk]:
        """
        Find the chunks in the documents of a project that match a query best.

        The caller must have checked that the user may see the project.

        Args:
            project_id: The project to search.
            query: A question or a few words, in any language.
            limit: The most chunks to return.

        Returns:
            The chunks, the best match first.

        Raises:
            EmbedderUnavailableError: The query cannot be embedded at the moment.
        """

        async with self.unit_of_work() as uow:
            documents = await uow.document_repo.list_searchable_documents(project_id)

        if not documents:
            return []

        file_names = {document.id: document.file_name for document in documents}
        [vector] = await self.embedder.embed([query])
        indexed_chunks = await self.chunk_index.search_chunks(
            list(file_names), query, vector, limit
        )

        return [
            FoundChunk(indexed.document_id, file_names[indexed.document_id], indexed.chunk)
            for indexed in indexed_chunks
        ]
