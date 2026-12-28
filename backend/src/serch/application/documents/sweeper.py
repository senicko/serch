import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from serch.application.documents.files import FILE_DELETION_DELAY, list_document_keys
from serch.application.documents.ports import DocumentUnitOfWork
from serch.application.files.ports import FileStorage

UPLOAD_PATIENCE = timedelta(days=1)
"""How long a document may wait for its file."""

FILE_BATCH_SIZE = 100

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocumentSweeperService:
    """Removes what unfinished uploads and deleted documents leave behind."""

    unit_of_work: Callable[[], DocumentUnitOfWork]
    file_storage: FileStorage

    async def delete_abandoned_uploads(self) -> None:
        """Delete the documents whose file never arrived."""

        async with self.unit_of_work() as uow:
            document_ids = await uow.document_repo.delete_abandoned_uploads(UPLOAD_PATIENCE)

            for document_id in document_ids:
                for key in list_document_keys(document_id):
                    await uow.file_deletion_repo.add_deletion(key, FILE_DELETION_DELAY)

            await uow.commit()

        for document_id in document_ids:
            logger.info("Document %s was deleted, because its file never arrived", document_id)

    async def delete_unneeded_files(self) -> int:
        """
        Delete one batch of files whose document is gone.

        Returns:
            The number of deleted files. Zero means none is due.
        """

        async with self.unit_of_work() as uow:
            keys = await uow.file_deletion_repo.list_due_keys(FILE_BATCH_SIZE)

        deleted_keys: list[str] = []

        try:
            for key in keys:
                await self.file_storage.delete(key)
                deleted_keys.append(key)
        finally:
            if deleted_keys:
                async with self.unit_of_work() as uow:
                    await uow.file_deletion_repo.remove_deletions(deleted_keys)
                    await uow.commit()

        return len(deleted_keys)
