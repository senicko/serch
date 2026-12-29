from datetime import timedelta
from uuid import UUID

from pydantic import TypeAdapter

from serch.domain.ingestion.models import Chunk

UPLOAD_LINK_LIFETIME = timedelta(minutes=15)
"""How long the upload of a document may be started after it was announced."""

DOWNLOAD_LINK_LIFETIME = timedelta(minutes=5)
"""How long the download of a document may be started after its link was requested."""

CONTENT_DELETION_DELAY = UPLOAD_LINK_LIFETIME + timedelta(hours=1)
"""How long the files and chunks of a deleted document stay, so that no job can bring them back."""


CHUNKS_ADAPTER = TypeAdapter(list[Chunk])
"""Reads and writes the file with the chunks of a document."""


def get_original_key(document_id: UUID) -> str:
    """Return the key under which the uploaded file of a document is stored."""

    return f"documents/{document_id}/original.pdf"


def get_parsed_key(document_id: UUID) -> str:
    """Return the key under which the content that was read from a document is stored."""

    return f"documents/{document_id}/parsed.json"


def get_chunks_key(document_id: UUID) -> str:
    """Return the key under which the chunks of a document are stored."""

    return f"documents/{document_id}/chunks.json"


def list_document_keys(document_id: UUID) -> list[str]:
    """Return the keys of all files that a document may have."""

    return [
        get_original_key(document_id),
        get_parsed_key(document_id),
        get_chunks_key(document_id),
    ]
