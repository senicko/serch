from datetime import timedelta
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.application.outbox.ports import OutboxRepo
from serch.domain.ingestion.models import DocumentClaim, ParsedDocument
from serch.domain.projects.models import DocumentErrorCode


class DocumentParser(Protocol):
    """Reads PDF files."""

    async def parse(self, content: bytes) -> ParsedDocument:
        """
        Read the text of a PDF and split it into chunks.

        Raises:
            UnreadableDocumentError: The file could not be read completely.
            ParsingTimedOutError: Reading the file took too long.
        """
        ...


class IngestionRepo(Protocol):
    """Hands documents to workers and saves how far their ingestion has come."""

    async def claim_document(self, document_id: UUID, lease: timedelta) -> DocumentClaim | None:
        """Give a queued document to a worker, or return None if it is not queued."""
        ...

    async def renew_lease(self, claim: DocumentClaim, lease: timedelta) -> bool:
        """Extend a lease and return whether the worker still holds the document."""
        ...

    async def release_document(self, claim: DocumentClaim) -> bool:
        """Queue a document again and return whether the worker still held it."""
        ...

    async def finish_ingestion(self, claim: DocumentClaim) -> bool:
        """Mark a document as searchable and return whether the worker still held it."""
        ...

    async def fail_document(self, claim: DocumentClaim, error_code: DocumentErrorCode) -> bool:
        """End an ingestion that cannot succeed and return whether the worker still held it."""
        ...

    async def fail_abandoned_documents(self, max_attempts: int) -> list[UUID]:
        """
        End the ingestion of documents whose last allowed worker has died.

        Returns:
            The IDs of these documents.
        """
        ...

    async def requeue_stalled_documents(self, patience: timedelta) -> list[UUID]:
        """
        Queue documents again whose worker has died or whose job may be lost.

        Args:
            patience: How long a queued document may wait for a worker.

        Returns:
            The IDs of these documents. Each needs a new job.
        """
        ...


class IngestionUnitOfWork(Protocol):
    """Transaction over ingestions and their jobs that is rolled back unless committed."""

    @property
    def ingestion_repo(self) -> IngestionRepo: ...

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
