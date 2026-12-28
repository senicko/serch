from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import uuid4

import pytest
from aws_sdk_s3 import AsyncS3Client
from smithy_core.exceptions import CallError

from serch.config import FileStorageSettings
from serch.domain.files.errors import FileStorageUnavailableError, StoredFileNotFoundError
from serch.infrastructure.storage import s3
from serch.infrastructure.storage.s3 import S3FileStorage, create_s3_client
from tests.integration.support.s3 import run_broken_s3

KEY = f"documents/{uuid4()}/original.pdf"
"""Differs in every test run, so that two runs at once can share the bucket."""


async def create_client(
    settings: FileStorageSettings,
    endpoint_url: str | None = None,
    secret_access_key: str | None = None,
) -> AsyncS3Client:
    """Create a client for the test server, unless another address or secret is given."""

    return await create_s3_client(
        endpoint_url or settings.s3_endpoint_url,
        settings.s3_region,
        settings.s3_access_key_id,
        secret_access_key or settings.s3_secret_access_key.get_secret_value(),
    )


@pytest.fixture
def settings() -> FileStorageSettings:
    return FileStorageSettings()


@pytest.fixture
async def storage(settings: FileStorageSettings) -> AsyncIterator[S3FileStorage]:
    """Storage in the test bucket. The file under `KEY` is deleted after the test."""

    async with await create_client(settings) as client:
        storage = S3FileStorage(client, settings.s3_bucket)
        yield storage

        await storage.delete(KEY)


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
    settings: FileStorageSettings, monkeypatch: pytest.MonkeyPatch, response: bytes | None
) -> None:
    monkeypatch.setattr(s3, "OPERATION_TIMEOUT", timedelta(seconds=1))

    async with (
        run_broken_s3(response) as endpoint_url,
        await create_client(settings, endpoint_url=endpoint_url) as client,
    ):
        with pytest.raises(FileStorageUnavailableError):
            await S3FileStorage(client, settings.s3_bucket).read(KEY)


async def test_wrong_credentials_are_not_reported_as_an_outage(
    settings: FileStorageSettings,
) -> None:
    async with await create_client(settings, secret_access_key="wrong") as client:  # noqa: S106
        with pytest.raises(CallError, match="SignatureDoesNotMatch"):
            await S3FileStorage(client, settings.s3_bucket).read(KEY)
