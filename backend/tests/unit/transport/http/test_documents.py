from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from serch.domain.files.errors import FileStorageUnavailableError
from serch.domain.projects.models import Document
from tests.unit.support.problems import assert_problem

DOCUMENT = Document(
    uuid4(), uuid4(), "paper.pdf", 9, "uploading", None, datetime(2026, 12, 28, tzinfo=UTC)
)
DOCUMENTS = f"/projects/{DOCUMENT.project_id}/documents"
BODY = {
    "file_name": "paper.pdf",
    "size_bytes": 50_000_000,
    "sha256": "0a" * 32,
}


async def test_file_of_the_largest_size_is_accepted(
    user_client: AsyncClient, document_service: Mock
) -> None:
    document_service.start_upload.return_value = (DOCUMENT, None)
    assert (await user_client.post(DOCUMENTS, json=BODY)).status_code == 200


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("size_bytes", 50_000_001),
        ("size_bytes", 0),
        ("sha256", "0a" * 31),
        ("file_name", "a\0b"),
    ],
)
async def test_invalid_file_description_is_rejected(
    user_client: AsyncClient, document_service: Mock, field: str, value: object
) -> None:
    response = await user_client.post(DOCUMENTS, json=BODY | {field: value})
    assert_problem(response, 422, "/problems/invalid-request")
    assert [error["pointer"] for error in response.json()["errors"]] == [f"#/{field}"]
    assert document_service.mock_calls == []


async def test_unavailable_file_storage_is_reported(
    user_client: AsyncClient, document_service: Mock
) -> None:
    document_service.finish_upload.side_effect = FileStorageUnavailableError
    response = await user_client.post(f"/documents/{DOCUMENT.id}/complete")
    assert_problem(response, 503, "/problems/file-storage-unavailable")
