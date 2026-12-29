from datetime import timedelta
from uuid import UUID

UPLOAD_LINK_LIFETIME = timedelta(minutes=15)
"""How long the upload of a document may be started after it was announced."""

FILE_DELETION_DELAY = UPLOAD_LINK_LIFETIME + timedelta(hours=1)
"""How long a deleted document keeps its file, so that no running upload can bring it back."""


def get_original_key(document_id: UUID) -> str:
    """Return the key under which the uploaded file of a document is stored."""

    return f"documents/{document_id}/original.pdf"
