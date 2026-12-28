from collections.abc import Sequence
from datetime import timedelta
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.application.outbox.ports import OutboxRepo
from serch.domain.projects.models import Document


class DocumentRepo(Protocol):
    """Reads and changes documents, limited to those of the given user where one is given."""

    async def start_upload(
        self, user_id: UUID, project_id: UUID, file_name: str, size_bytes: int, sha256: bytes
    ) -> Document | None:
        """
        Add a document that waits for its file, or start its unfinished upload again.

        Returns:
            The document, or None if its file has already arrived or the user has no such project.
        """
        ...

    async def find_document(self, user_id: UUID, document_id: UUID) -> Document | None: ...

    async def find_document_by_hash(
        self, user_id: UUID, project_id: UUID, sha256: bytes
    ) -> Document | None:
        """Return the document of a project whose file has this SHA-256 hash."""
        ...

    async def finish_upload(self, user_id: UUID, document_id: UUID) -> Document | None:
        """
        Queue a document whose file has arrived.

        Returns:
            The queued document, or None if the user has no such document that waits for its file.
        """
        ...

    async def delete_document(self, user_id: UUID, document_id: UUID) -> bool:
        """
        Delete a document, but not its files and chunks.

        Returns:
            Whether the user had such a document.
        """
        ...

    async def delete_abandoned_uploads(self, patience: timedelta) -> list[UUID]:
        """
        Delete the documents of all users that have waited longer than `patience` for their file.

        Returns:
            The IDs of these documents. Their files must be deleted too.
        """
        ...


class DocumentDeletionRepo(Protocol):
    """Remembers the deleted documents whose files and chunks still exist."""

    async def add_deletion(self, document_id: UUID, delay: timedelta) -> None:
        """Remember to delete the content of a document once the delay has passed."""
        ...

    async def list_due_document_ids(self, limit: int) -> list[UUID]:
        """Return up to `limit` documents whose delay has passed, the longest waiting first."""
        ...

    async def remove_deletions(self, document_ids: Sequence[UUID]) -> None:
        """Forget about documents whose content has been deleted."""
        ...


class DocumentUnitOfWork(Protocol):
    """Transaction over documents, their deletion and jobs that is rolled back unless committed."""

    @property
    def document_repo(self) -> DocumentRepo: ...

    @property
    def document_deletion_repo(self) -> DocumentDeletionRepo: ...

    @property
    def outbox_repo(self) -> OutboxRepo: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...
