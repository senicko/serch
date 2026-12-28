from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

from langchain.tools import BaseTool, ToolException, tool

from serch.application.knowledge.service import KnowledgeService
from serch.domain.ingestion.models import Chunk
from serch.domain.knowledge.chunk_ids import ChunkId
from serch.domain.knowledge.models import Section
from serch.domain.projects.errors import DocumentNotFoundError

FOUND_CHUNK_COUNT = 6
"""How many chunks a search returns, which are about 2,500 tokens."""

READ_CHUNK_COUNT = 8
"""How many chunks can be read at once, which are about 3,000 tokens."""


def create_document_tools(project_id: UUID, knowledge_service: KnowledgeService) -> list[BaseTool]:
    """Create the tools that search and read the documents of one project."""

    @tool
    async def list_documents() -> str:
        """List the documents of the project with their IDs, which the other document tools need."""

        documents = await knowledge_service.list_documents(project_id)
        if not documents:
            return "The project has no documents that can be read."

        return "\n".join(
            f"{document.file_name}, document_id {document.id}" for document in documents
        )

    @tool
    async def get_document_outline(document_id: UUID) -> str:
        """
        Get the sections of a document, with the page and the position where each one starts.

        Use it to see what a document covers, and to find where to start reading.

        Args:
            document_id: ID of the document, from `list_documents` or `search_documents`.
        """

        with explain_missing_document(document_id):
            outline = await knowledge_service.get_document_outline(project_id, document_id)

        return "\n".join(
            [f"Sections of {outline.file_name}", *map(format_section, outline.sections)]
        )

    @tool(response_format="content_and_artifact")
    async def search_documents(
        query: str, document_id: UUID | None = None
    ) -> tuple[str, list[str]]:
        """
        Search the documents of the project and get the pieces of text that fit best.

        It finds text with a similar meaning and text with the same words. The best results come
        first, but some may not fit at all.

        Args:
            query: A short question or a few words about one thing.
            document_id: ID of the only document to search. Leave it out to search all of them.
        """

        with explain_missing_document(document_id):
            found_chunks = await knowledge_service.search_chunks(
                project_id, query, FOUND_CHUNK_COUNT, document_id
            )

        if not found_chunks:
            return "Nothing was found.", []

        content = "\n\n".join(
            f"{found.file_name}, document_id {found.document_id}\n"
            f"{format_chunk(found.document_id, found.chunk)}"
            for found in found_chunks
        )

        return content, [
            str(ChunkId(found.document_id, found.chunk.position)) for found in found_chunks
        ]

    @tool(response_format="content_and_artifact")
    async def read_document(document_id: UUID, position: int = 0) -> tuple[str, list[str]]:
        """
        Read a few pages of a document, from a position onwards.

        Use it to read what surrounds a search result, or to read a section in full. To see what
        comes before a result, start a little earlier than its position.

        Args:
            document_id: ID of the document, from `list_documents` or `search_documents`.
            position: Where to start, from a search result or the outline. 0 is the beginning.
        """

        with explain_missing_document(document_id):
            excerpt = await knowledge_service.read_document(
                project_id, document_id, position, READ_CHUNK_COUNT
            )

        if not excerpt.chunks:
            raise ToolException(f"{excerpt.file_name} ends before position {position}.")

        ending = (
            "This is the end of the document."
            if excerpt.next_position is None
            else f"The document continues at position {excerpt.next_position}."
        )

        chunks = [format_chunk(document_id, chunk) for chunk in excerpt.chunks]

        return "\n\n".join([excerpt.file_name, *chunks, ending]), [
            str(ChunkId(document_id, chunk.position)) for chunk in excerpt.chunks
        ]

    return [list_documents, get_document_outline, search_documents, read_document]


@contextmanager
def explain_missing_document(document_id: UUID | None) -> Generator[None]:
    """
    Tell the model what to do if the document is not in the project.

    Raises:
        ToolException: The block raised `DocumentNotFoundError`.
    """

    try:
        yield
    except DocumentNotFoundError as error:
        raise ToolException(
            f"The project has no document {document_id}. Use an ID from list_documents."
        ) from error


def format_section(section: Section) -> str:
    """Return the headings of a section and where it starts."""

    headings = " > ".join(section.headings)

    return f"Position {section.position}, page {section.page_number}: {headings}"


def format_chunk(document_id: UUID, chunk: Chunk) -> str:
    """Return the text of a chunk with its ID and its place, marked as quoted text."""

    short_id = ChunkId(document_id, chunk.position).short_form

    pages = ", ".join(map(str, chunk.page_numbers))
    headings = " > ".join(chunk.headings)

    return (
        f'<chunk id="{short_id}" position="{chunk.position}" page="{pages}">\n'
        f"{headings}\n{chunk.text}\n</chunk>"
    )
