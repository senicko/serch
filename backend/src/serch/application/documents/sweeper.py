import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from serch.application.documents.files import CONTENT_DELETION_DELAY, list_document_keys
from serch.application.documents.ports import DocumentUnitOfWork
from serch.application.files.ports import FileStorage
from serch.application.knowledge.ports import ChunkIndex

UPLOAD_PATIENCE = timedelta(days=1)
"""How long a document may wait for its file."""

DELETION_BATCH_SIZE = 20

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocumentSweeperService:
    """Removes what unfinished uploads and deleted documents leave behind."""

    unit_of_work: Callable[[], DocumentUnitOfWork]
    file_storage: FileStorage
    chunk_index: ChunkIndex

    async def delete_abandoned_uploads(self) -> None:
        """Delete the documents whose file never arrived."""

        async with self.unit_of_work() as uow:
            document_ids = await uow.document_repo.delete_abandoned_uploads(UPLOAD_PATIENCE)

            for document_id in document_ids:
                await uow.document_deletion_repo.add_deletion(document_id, CONTENT_DELETION_DELAY)

            await uow.commit()

        for document_id in document_ids:
            logger.info("Document %s was deleted, because its file never arrived", document_id)

    async def delete_unneeded_content(self) -> int:
        """
        Delete the files and chunks of one batch of deleted documents.

        Returns:
            The number of these documents. Zero means none is due.
        """

        async with self.unit_of_work() as uow:
            document_ids = await uow.document_deletion_repo.list_due_document_ids(
                DELETION_BATCH_SIZE
            )

        if not document_ids:
            return 0

        await self.chunk_index.delete_chunks(document_ids)

        for document_id in document_ids:
            for key in list_document_keys(document_id):
                await self.file_storage.delete(key)

        async with self.unit_of_work() as uow:
            await uow.document_deletion_repo.remove_deletions(document_ids)
            await uow.commit()

        return len(document_ids)
