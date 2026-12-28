import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import NoReturn
from uuid import UUID

from pydantic import TypeAdapter

from serch.application.documents.files import get_chunks_key, get_original_key, get_parsed_key
from serch.application.files.ports import FileStorage
from serch.application.ingestion.ports import DocumentParser, IngestionUnitOfWork
from serch.application.knowledge.service import KnowledgeService
from serch.application.outbox.ports import IngestionJob
from serch.domain.files.errors import FileStorageUnavailableError, StoredFileNotFoundError
from serch.domain.ingestion.errors import (
    DocumentLostError,
    DocumentWithoutTextError,
    ParsingTimedOutError,
    UnreadableDocumentError,
)
from serch.domain.ingestion.models import Chunk, DocumentClaim
from serch.domain.knowledge.errors import EmbedderUnavailableError
from serch.domain.projects.models import DocumentErrorCode

INGESTION_LEASE = timedelta(minutes=1)
LEASE_RENEWAL_SECONDS = 10

CHUNKS_ADAPTER = TypeAdapter(list[Chunk])

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestionService:
    """Reads uploaded documents and makes them searchable."""

    unit_of_work: Callable[[], IngestionUnitOfWork]
    file_storage: FileStorage
    document_parser: DocumentParser
    knowledge_service: KnowledgeService

    async def ingest_document(self, document_id: UUID) -> None:
        """
        Read a queued document and make it searchable.

        Does nothing if the document was deleted, is already searchable or is held by another
        worker.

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
        except (FileStorageUnavailableError, EmbedderUnavailableError) as error:
            logger.warning("Document %s has to wait: %s", document_id, type(error).__name__)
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
            EmbedderUnavailableError: The chunks could not be embedded.
        """

        error_code: DocumentErrorCode | None = None

        try:
            await self._index_document_while_leased(claim)
        except UnreadableDocumentError:
            error_code = "unreadable-document"
        except DocumentWithoutTextError:
            error_code = "no-text"
        except ParsingTimedOutError:
            error_code = "parsing-timed-out"

        async with self.unit_of_work() as uow:
            if error_code is None:
                is_saved = await uow.ingestion_repo.finish_ingestion(claim)
            else:
                is_saved = await uow.ingestion_repo.fail_document(claim, error_code)

            if not is_saved:
                raise DocumentLostError

            await uow.commit()

        logger.info(
            "Ingestion of document %s ended with %s", claim.document_id, error_code or "success"
        )

    async def _index_document_while_leased(self, claim: DocumentClaim) -> None:
        index_task = asyncio.create_task(self._index_document(claim.document_id))
        lease_task = asyncio.create_task(self._renew_lease_until_lost(claim))
        tasks = (index_task, lease_task)

        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

            if not index_task.done():
                lease_task.result()

            index_task.result()
        finally:
            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

    async def _index_document(self, document_id: UUID) -> None:
        """
        Make a document searchable, without parsing it again if an earlier worker already did.

        Raises:
            UnreadableDocumentError: The file could not be read completely.
            DocumentWithoutTextError: The file contains no text.
            ParsingTimedOutError: Reading the file took too long.
            FileStorageUnavailableError: The files could not be read or saved.
            EmbedderUnavailableError: The chunks could not be embedded.
        """

        try:
            content = await self.file_storage.read(get_chunks_key(document_id))
            chunks = CHUNKS_ADAPTER.validate_json(content)
        except StoredFileNotFoundError:
            chunks = await self._parse_document(document_id)

        await self.knowledge_service.index_chunks(document_id, chunks)

    async def _parse_document(self, document_id: UUID) -> list[Chunk]:
        """
        Read the file of a document, then store and return its chunks.

        Raises:
            UnreadableDocumentError: The file could not be read completely.
            DocumentWithoutTextError: The file contains no text.
            ParsingTimedOutError: Reading the file took too long.
            FileStorageUnavailableError: The files could not be read or saved.
        """

        original = await self.file_storage.read(get_original_key(document_id))
        parsed_document = await self.document_parser.parse(original)
        chunks = parsed_document.chunks
        if not chunks:
            raise DocumentWithoutTextError

        await self.file_storage.save(get_parsed_key(document_id), parsed_document.content)
        await self.file_storage.save(get_chunks_key(document_id), CHUNKS_ADAPTER.dump_json(chunks))

        return chunks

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
