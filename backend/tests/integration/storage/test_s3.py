import asyncio
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from smithy_core.exceptions import CallError

from serch.application.files.ports import FileStart, UploadLink
from serch.config import FileStorageSettings
from serch.domain.files.errors import FileStorageUnavailableError, StoredFileNotFoundError
from serch.infrastructure.storage import s3
from serch.infrastructure.storage.s3 import S3FileStorage, open_s3_file_storage
from tests.integration.support.s3 import run_broken_s3

KEY = f"documents/{uuid4()}/original.pdf"
"""Differs in every test run, so that two runs at once can share the bucket."""


def open_storage(
    endpoint_url: str | None = None, secret_access_key: str | None = None
) -> AbstractAsyncContextManager[S3FileStorage]:
    """Open the test bucket, at another address or with another secret if one is given."""

    settings = FileStorageSettings()

    return open_s3_file_storage(
        endpoint_url or settings.s3_endpoint_url,
        settings.s3_region,
        settings.s3_bucket,
        settings.s3_access_key_id,
        secret_access_key or settings.s3_secret_access_key.get_secret_value(),
    )


@pytest.fixture
async def storage() -> AsyncIterator[S3FileStorage]:
    """Storage in the test bucket. The file under `KEY` is deleted after the test."""

    async with open_storage() as storage:
        yield storage

        await storage.delete(KEY)


async def upload(link: UploadLink, content: bytes) -> int:
    """Send content to an upload link and return the status of the answer."""

    async with AsyncClient() as client:
        return (await client.put(link.url, content=content, headers=link.headers)).status_code


async def test_saving_again_replaces_the_file(storage: S3FileStorage) -> None:
    await storage.save(KEY, b"%PDF first")
    await storage.save(KEY, b"%PDF second")

    assert await storage.read(KEY) == b"%PDF second"


async def test_deleted_file_is_gone_and_can_be_deleted_again(storage: S3FileStorage) -> None:
    await storage.save(KEY, b"%PDF")
    await storage.delete(KEY)
    await storage.delete(KEY)

    with pytest.raises(StoredFileNotFoundError):
        await storage.read(KEY)


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(b"HTTP/1.1 503 X\r\nContent-Length: 0\r\n\r\n", id="server error"),
        pytest.param(b"HTTP/1.1 200 OK\r\nContent-Length: 9\r\n\r\n%PDF", id="cut-off file"),
        pytest.param(b"", id="lost connection"),
        pytest.param(None, id="no reply"),
    ],
)
async def test_outage_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch, response: bytes | None
) -> None:
    monkeypatch.setattr(s3, "OPERATION_TIMEOUT", timedelta(seconds=1))

    async with run_broken_s3(response) as url, open_storage(endpoint_url=url) as storage:
        with pytest.raises(FileStorageUnavailableError):
            await storage.read(KEY)


async def test_wrong_credentials_are_not_reported_as_an_outage() -> None:
    async with open_storage(secret_access_key="wrong") as storage:  # noqa: S106
        with pytest.raises(CallError, match="SignatureDoesNotMatch"):
            await storage.read(KEY)


async def test_upload_link_accepts_only_the_described_file(storage: S3FileStorage) -> None:
    content = b"%PDF approved"
    link = await storage.create_upload_link(
        KEY, len(content), sha256(content).digest(), timedelta(minutes=1)
    )

    assert await upload(link, b"%PDF replaced") == 400
    assert await upload(link, content + b"!") == 403

    with pytest.raises(StoredFileNotFoundError):
        await storage.read(KEY)

    assert await upload(link, content) == 200
    assert await storage.read_start(KEY, 4) == FileStart(b"%PDF", 13)


async def test_download_link_names_the_content_type_and_expires(storage: S3FileStorage) -> None:
    await storage.save(KEY, b"%PDF")
    link = await storage.create_download_link(KEY, "text/plain", timedelta(seconds=2))

    async with AsyncClient() as client:
        response = await client.get(link)
        assert (response.status_code, response.content) == (200, b"%PDF")
        assert response.headers["Content-Type"] == "text/plain"

        await asyncio.sleep(3.1)
        assert (await client.get(link)).status_code == 403
