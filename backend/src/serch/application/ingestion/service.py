import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import NoReturn
from uuid import UUID

from serch.application.documents.files import get_chunks_key, get_original_key, get_parsed_key
from serch.application.files.ports import FileStorage
from serch.application.ingestion.ports import DocumentParser, IngestionUnitOfWork
from serch.application.outbox.ports import IngestionJob
from serch.domain.files.errors import FileStorageUnavailableError
from serch.domain.ingestion.errors import (
    DocumentLostError,
    DocumentWithoutTextError,
    ParsingTimedOutError,
    UnreadableDocumentError,
)
from serch.domain.ingestion.models import DocumentClaim
from serch.domain.projects.models import DocumentErrorCode

INGESTION_LEASE = timedelta(minutes=1)
LEASE_RENEWAL_SECONDS = 10

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestionService:
    """Reads uploaded documents and saves their chunks."""

    unit_of_work: Callable[[], IngestionUnitOfWork]
    file_storage: FileStorage
    document_parser: DocumentParser

    async def ingest_document(self, document_id: UUID) -> None:
        """
        Read a queued document and save its chunks.

        Does nothing if the document was deleted, is already read or is held by another worker.

        Raises:
            asyncio.CancelledError: The call was cancelled. The document is queued again for
                another worker.
        """

        async with self.unit_of_work() as uow:
            claim = await uow.ingestion_repo.claim_document(document_id, INGESTION_LEASE)
            await uow.commit()

        if claim is None:
            logger.info("Document %s has nothing left to do", document_id)
            return

        logger.info("Ingestion of document %s started, attempt %d", document_id, claim.attempt)

        try:
            await self._work_on_document(claim)
        except DocumentLostError:
            logger.warning("Document %s was deleted or taken over by another worker", document_id)
        except FileStorageUnavailableError:
            logger.warning("Document %s has to wait for the file storage", document_id)
            await self._release_document(claim, has_new_job=False)
        except asyncio.CancelledError:
            logger.info("Document %s is handed to another worker", document_id)
            await self._release_document(claim, has_new_job=True)
            raise

    async def _work_on_document(self, claim: DocumentClaim) -> None:
        """
        Read a claimed document while renewing its lease, then save the outcome.

        Raises:
            DocumentLostError: The worker no longer holds the document.
            FileStorageUnavailableError: The files could not be read or saved.
        """

        error_code: DocumentErrorCode | None = None

        try:
            await self._save_chunks_while_leased(claim)
        except UnreadableDocumentError:
            error_code = "unreadable-document"
        except DocumentWithoutTextError:
            error_code = "no-text"
        except ParsingTimedOutError:
            error_code = "parsing-timed-out"

        async with self.unit_of_work() as uow:
            if error_code is None:
                is_saved = await uow.ingestion_repo.finish_parsing(claim)
            else:
                is_saved = await uow.ingestion_repo.fail_document(claim, error_code)

            if not is_saved:
                raise DocumentLostError

            await uow.commit()

        logger.info(
            "Ingestion of document %s ended with %s", claim.document_id, error_code or "success"
        )

    async def _save_chunks_while_leased(self, claim: DocumentClaim) -> None:
        save_task = asyncio.create_task(self._save_chunks(claim.document_id))
        lease_task = asyncio.create_task(self._renew_lease_until_lost(claim))
        tasks = (save_task, lease_task)

        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

            if not save_task.done():
                lease_task.result()

            save_task.result()
        finally:
            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

    async def _save_chunks(self, document_id: UUID) -> None:
        """
        Read the file of a document and store what it contains.

        Raises:
            UnreadableDocumentError: The file could not be read completely.
            DocumentWithoutTextError: The file contains no text.
            ParsingTimedOutError: Reading the file took too long.
            FileStorageUnavailableError: The files could not be read or saved.
        """

        original = await self.file_storage.read(get_original_key(document_id))
        parsed_document = await self.document_parser.parse(original)
        if not parsed_document.chunks:
            raise DocumentWithoutTextError

        chunks = [asdict(chunk) for chunk in parsed_document.chunks]
        chunks_content = json.dumps(chunks, ensure_ascii=False).encode()

        await self.file_storage.save(get_parsed_key(document_id), parsed_document.content)
        await self.file_storage.save(get_chunks_key(document_id), chunks_content)

    async def _renew_lease_until_lost(self, claim: DocumentClaim) -> NoReturn:
        """
        Renew the lease regularly.

        Raises:
            DocumentLostError: The worker no longer holds the document.
        """

        while True:
            await asyncio.sleep(LEASE_RENEWAL_SECONDS)

            try:
                async with self.unit_of_work() as uow:
                    is_held = await uow.ingestion_repo.renew_lease(claim, INGESTION_LEASE)
                    await uow.commit()
            except Exception:
                logger.exception("The lease of document %s could not be renewed", claim.document_id)
            else:
                if not is_held:
                    raise DocumentLostError

    async def _release_document(self, claim: DocumentClaim, has_new_job: bool) -> None:
        """
        Queue a claimed document again, if the caller still holds it.

        Args:
            claim: The claim of the caller.
            has_new_job: Whether another worker should start at once. Otherwise the sweeper adds a
                job after a few minutes.
        """

        async with self.unit_of_work() as uow:
            if await uow.ingestion_repo.release_document(claim):
                if has_new_job:
                    await uow.outbox_repo.add_message(IngestionJob(claim.document_id))

                await uow.commit()
