from dataclasses import dataclass
from uuid import UUID

from serch.domain.ingestion.models import Chunk


@dataclass(frozen=True)
class FoundChunk:
    """A chunk that matches a search, with the document it belongs to."""

    document_id: UUID
    file_name: str
    chunk: Chunk


@dataclass(frozen=True)
class Section:
    """A part of a document under one heading."""

    headings: list[str]
    """The heading of the section, after those of the sections around it."""
    position: int
    """Position of its first chunk."""
    page_number: int
    """Page on which it starts."""


@dataclass(frozen=True)
class DocumentOutline:
    """The sections of a document in reading order."""

    file_name: str
    sections: list[Section]


@dataclass(frozen=True)
class DocumentExcerpt:
    """Consecutive chunks of a document."""

    file_name: str
    chunks: list[Chunk]
    next_position: int | None
    """Where the document continues, or None if it ends with this excerpt."""
