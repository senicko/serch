from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from serch.application.documents.files import (
    CHUNKS_ADAPTER,
    CONTENT_DELETION_DELAY,
    DOWNLOAD_LINK_LIFETIME,
    UPLOAD_LINK_LIFETIME,
    get_chunks_key,
    get_original_key,
)
from serch.application.documents.ports import DocumentUnitOfWork
from serch.application.files.ports import FileStorage, UploadLink
from serch.application.outbox.ports import IngestionJob
from serch.domain.files.errors import StoredFileNotFoundError
from serch.domain.ingestion.models import Chunk
from serch.domain.knowledge.chunk_ids import ChunkId
from serch.domain.projects.errors import (
    ChunkNotFoundError,
    DocumentNotFoundError,
    DocumentNotUploadedError,
    InvalidDocumentError,
    ProjectNotFoundError,
)
from serch.domain.projects.models import Document

PDF_MARKER = b"%PDF-"

PDF_MARKER_RANGE = 1024
"""How many bytes from the start of a PDF may contain the marker, as PDF readers accept."""


@dataclass(frozen=True)
class DocumentService:
    """Adds documents to the projects of a user, shows them and deletes them."""

    unit_of_work: Callable[[], DocumentUnitOfWork]
    file_storage: FileStorage

    async def start_upload(
        self, user_id: UUID, project_id: UUID, file_name: str, size_bytes: int, sha256: bytes
    ) -> tuple[Document, UploadLink | None]:
        """
        Add a document and return where to upload its file.

        Returns:
            The document, which is an existing one if the project already contains this file. The
            link is None if the file has already arrived.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """

        async with self.unit_of_work() as uow:
            document = await uow.document_repo.start_upload(
                user_id, project_id, file_name, size_bytes, sha256
            )

            if document is None:
                document = await uow.document_repo.find_document_by_hash(
                    user_id, project_id, sha256
                )
                if document is None:
                    raise ProjectNotFoundError

                return document, None

            await uow.commit()

        link = await self.file_storage.create_upload_link(
            get_original_key(document.id), size_bytes, sha256, UPLOAD_LINK_LIFETIME
        )

        return document, link

    async def finish_upload(self, user_id: UUID, document_id: UUID) -> Document:
        """
        Check the uploaded file and queue the document, unless that has already happened.

        Raises:
            DocumentNotFoundError: The user has no such document.
            DocumentNotUploadedError: The file has not arrived.
            InvalidDocumentError: The file is not the announced PDF. The document was deleted.
            FileStorageUnavailableError: The file could not be checked.
        """

        document = await self._get_document(user_id, document_id)
        if document.status != "uploading":
            return document

        try:
            start = await self.file_storage.read_start(
                get_original_key(document_id), PDF_MARKER_RANGE
            )
        except StoredFileNotFoundError as error:
            raise DocumentNotUploadedError from error

        if start.size_bytes != document.size_bytes or PDF_MARKER not in start.content:
            await self.delete_document(user_id, document_id)
            raise InvalidDocumentError

        async with self.unit_of_work() as uow:
            queued_document = await uow.document_repo.finish_upload(user_id, document_id)

            if queued_document is not None:
                await uow.outbox_repo.add_message(IngestionJob(document_id))
                await uow.commit()

        return queued_document or await self._get_document(user_id, document_id)

    async def create_download_link(self, user_id: UUID, document_id: UUID) -> str:
        """
        Return a URL from which the file of a document can be downloaded for a few minutes.

        Raises:
            DocumentNotFoundError: The user has no such document.
            DocumentNotUploadedError: The file has not arrived.
        """

        document = await self._get_document(user_id, document_id)
        if document.status == "uploading":
            raise DocumentNotUploadedError

        return await self.file_storage.create_download_link(
            get_original_key(document_id), "application/pdf", DOWNLOAD_LINK_LIFETIME
        )

    async def get_chunk(self, user_id: UUID, chunk_id: ChunkId) -> tuple[Document, Chunk]:
        """
        Return a chunk and the document that contains it.

        Raises:
            DocumentNotFoundError: The user has no such document.
            ChunkNotFoundError: The document has no such chunk, or was not read yet.
            FileStorageUnavailableError: The chunk could not be read.
        """

        document = await self._get_document(user_id, chunk_id.document_id)

        try:
            content = await self.file_storage.read(get_chunks_key(document.id))
        except StoredFileNotFoundError as error:
            raise ChunkNotFoundError from error

        for chunk in CHUNKS_ADAPTER.validate_json(content):
            if chunk.position == chunk_id.position:
                return document, chunk

        raise ChunkNotFoundError

    async def delete_document(self, user_id: UUID, document_id: UUID) -> None:
        """
        Delete a document now and its files and chunks later.

        Raises:
            DocumentNotFoundError: The user has no such document.
        """

        async with self.unit_of_work() as uow:
            if not await uow.document_repo.delete_document(user_id, document_id):
                raise DocumentNotFoundError

            await uow.document_deletion_repo.add_deletion(document_id, CONTENT_DELETION_DELAY)
            await uow.commit()

    async def _get_document(self, user_id: UUID, document_id: UUID) -> Document:
        async with self.unit_of_work() as uow:
            document = await uow.document_repo.find_document(user_id, document_id)

        if document is None:
            raise DocumentNotFoundError

        return document
