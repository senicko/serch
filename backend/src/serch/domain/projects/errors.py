class ProjectNotFoundError(Exception):
    """The project does not exist or belongs to another user."""


class ChatNotFoundError(Exception):
    """The chat does not exist or belongs to another user."""


class ProjectHasDocumentsError(Exception):
    """The project still contains documents, so it cannot be deleted."""
