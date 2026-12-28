from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import groupby
from uuid import UUID

from serch.application.knowledge.ports import ChunkIndex, Embedder, KnowledgeUnitOfWork
from serch.domain.ingestion.models import Chunk
from serch.domain.knowledge.models import DocumentExcerpt, DocumentOutline, FoundChunk, Section
from serch.domain.projects.errors import DocumentNotFoundError
from serch.domain.projects.models import Document


@dataclass(frozen=True)
class KnowledgeService:
    """
    Makes documents searchable, searches them and reads them.

    The caller must have checked that the user may see the project.
    """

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

    async def list_documents(self, project_id: UUID) -> list[Document]:
        """Return the documents of a project that can be searched and read, sorted by name."""

        async with self.unit_of_work() as uow:
            return await uow.document_repo.list_searchable_documents(project_id)

    async def search_chunks(
        self, project_id: UUID, query: str, limit: int, document_id: UUID | None = None
    ) -> list[FoundChunk]:
        """
        Find the chunks in the documents of a project that match a query best.

        Args:
            project_id: The project to search.
            query: A question or a few words, in any language.
            limit: The most chunks to return.
            document_id: The only document to search, or None to search all of them.

        Returns:
            The chunks, the best match first.

        Raises:
            DocumentNotFoundError: The project has no such document that can be searched.
            EmbedderUnavailableError: The query cannot be embedded at the moment.
        """

        if document_id is None:
            documents = await self.list_documents(project_id)
        else:
            documents = [await self._find_document(project_id, document_id)]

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

    async def get_document_outline(self, project_id: UUID, document_id: UUID) -> DocumentOutline:
        """
        Return the sections of a document. A section without text of its own is left out.

        Raises:
            DocumentNotFoundError: The project has no such document that can be read.
        """

        document = await self._find_document(project_id, document_id)
        chunks = await self.chunk_index.read_chunks(document_id)
        sections: list[Section] = []

        for headings, section_chunks in groupby(chunks, key=lambda chunk: chunk.headings):
            first_chunk = next(section_chunks)
            sections.append(Section(headings, first_chunk.position, min(first_chunk.page_numbers)))

        return DocumentOutline(document.file_name, sections)

    async def read_document(
        self, project_id: UUID, document_id: UUID, start: int, limit: int
    ) -> DocumentExcerpt:
        """
        Read consecutive chunks of a document.

        Args:
            project_id: The project that contains the document.
            document_id: The document to read.
            start: Position of the first chunk.
            limit: The most chunks to return.

        Returns:
            The chunks, or none if the document ends before `start`.

        Raises:
            DocumentNotFoundError: The project has no such document that can be read.
        """

        document = await self._find_document(project_id, document_id)
        chunks = await self.chunk_index.read_chunks(document_id, start, limit + 1)
        next_position = chunks[limit].position if len(chunks) > limit else None

        return DocumentExcerpt(document.file_name, chunks[:limit], next_position)

    async def _find_document(self, project_id: UUID, document_id: UUID) -> Document:
        """
        Return a document of a project that can be searched and read.

        Raises:
            DocumentNotFoundError: The project has no such document.
        """

        for document in await self.list_documents(project_id):
            if document.id == document_id:
                return document

        raise DocumentNotFoundError
