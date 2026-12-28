from collections.abc import AsyncGenerator
from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from serch.dependencies import DocumentServiceDep
from serch.domain.files.errors import FileStorageUnavailableError
from serch.domain.projects.errors import (
    DocumentNotFoundError,
    DocumentNotUploadedError,
    InvalidDocumentError,
)
from serch.transport.http.auth import CurrentUserDep
from serch.transport.http.problems import Problem
from serch.transport.http.projects import format_document, report_project_errors
from serch.transport.http.text import reject_nul

MAX_DOCUMENT_SIZE = 50_000_000
"""Size in bytes of the largest file that can be uploaded."""


class StartUploadRequest(BaseModel):
    file_name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
        AfterValidator(reject_nul),
    ]
    size_bytes: Annotated[int, Field(ge=1, le=MAX_DOCUMENT_SIZE)]
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    """SHA-256 hash of the file, in lowercase hexadecimal digits."""


async def report_document_errors() -> AsyncGenerator[None]:
    """
    Turn the domain exceptions of documents into problems.

    Raises:
        Problem: The document was not found, its file is missing or invalid, or the file storage
            is unavailable.
    """

    try:
        yield
    except DocumentNotFoundError as error:
        raise Problem(
            HTTPStatus.NOT_FOUND,
            "document-not-found",
            "Document not found",
            "It may have been deleted. Choose another document.",
        ) from error
    except DocumentNotUploadedError as error:
        raise Problem(
            HTTPStatus.CONFLICT,
            "document-not-uploaded",
            "The file has not arrived",
            "Upload it again.",
        ) from error
    except InvalidDocumentError as error:
        raise Problem(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "invalid-document",
            "The file is not a PDF",
            "This file is not a PDF. Choose another file.",
        ) from error
    except FileStorageUnavailableError as error:
        raise Problem(
            HTTPStatus.SERVICE_UNAVAILABLE,
            "file-storage-unavailable",
            "Files cannot be stored at the moment",
            "Try again in a moment.",
        ) from error


router = APIRouter(
    tags=["Documents"],
    dependencies=[Depends(report_project_errors), Depends(report_document_errors)],
)


@router.post("/projects/{project_id:uuid}/documents")
async def start_upload(
    user: CurrentUserDep,
    document_service: DocumentServiceDep,
    project_id: UUID,
    body: StartUploadRequest,
) -> dict[str, Any]:
    document, link = await document_service.start_upload(
        user.id, project_id, body.file_name, body.size_bytes, bytes.fromhex(body.sha256)
    )

    return {
        "document": format_document(document),
        "upload": link
        and {
            "url": link.url,
            "headers": dict(link.headers),
        },
    }


@router.post("/documents/{document_id:uuid}/complete", status_code=HTTPStatus.ACCEPTED)
async def finish_upload(
    user: CurrentUserDep, document_service: DocumentServiceDep, document_id: UUID
) -> dict[str, Any]:
    document = await document_service.finish_upload(user.id, document_id)
    return {"document": format_document(document)}


@router.delete("/documents/{document_id:uuid}", status_code=HTTPStatus.NO_CONTENT)
async def delete_document(
    user: CurrentUserDep, document_service: DocumentServiceDep, document_id: UUID
) -> None:
    await document_service.delete_document(user.id, document_id)
