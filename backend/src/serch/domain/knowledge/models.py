from dataclasses import dataclass
from uuid import UUID

from serch.domain.ingestion.models import Chunk


@dataclass(frozen=True)
class FoundChunk:
    """A chunk that matches a search, with the document it belongs to."""

    document_id: UUID
    file_name: str
    chunk: Chunk
