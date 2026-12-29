class ProjectNotFoundError(Exception):
    """The project does not exist or belongs to another user."""


class ChatNotFoundError(Exception):
    """The chat does not exist or belongs to another user."""


class ProjectHasDocumentsError(Exception):
    """The project still contains documents, so it cannot be deleted."""


class DocumentNotFoundError(Exception):
    """The document does not exist or belongs to another user."""


class ChunkNotFoundError(Exception):
    """The document has no such chunk."""


class DocumentNotUploadedError(Exception):
    """The file of the document has not arrived in the file storage."""


class InvalidDocumentError(Exception):
    """The uploaded file is not a PDF or not the one that was announced."""
