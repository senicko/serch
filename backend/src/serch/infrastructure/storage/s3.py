import asyncio
from base64 import b64encode
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import botocore.session
from aiohttp import ClientError
from aws_sdk_s3 import AsyncS3Client, AsyncS3Config
from aws_sdk_s3.models import GetObjectOutput, NoSuchKey
from botocore.config import Config
from smithy_core.aio.types import AsyncBytesReader
from smithy_core.exceptions import CallError, SmithyError
from smithy_http.aio.aiohttp import AIOHTTPClient
from smithy_http.interfaces import HTTPClientConfiguration

from serch.application.files.ports import FileStart, UploadLink
from serch.domain.files.errors import FileStorageUnavailableError, StoredFileNotFoundError

CONNECT_TIMEOUT = timedelta(seconds=5)
"""How long one attempt may take to connect."""

OPERATION_TIMEOUT = timedelta(minutes=1)
"""How long an operation on one file may take, including repeated attempts."""


class S3FileStorage:
    """File storage that keeps every file as an object in one S3 bucket."""

    def __init__(self, client: AsyncS3Client, link_signer: Any, bucket: str) -> None:  # noqa: ANN401
        """
        Use existing clients.

        Args:
            client: Sends the requests to S3.
            link_signer: A botocore client for S3, which only signs links and sends nothing.
            bucket: Name of the bucket, which must exist.
        """

        self._client = client
        self._link_signer = link_signer
        self._bucket = bucket

    async def save(self, key: str, content: bytes) -> None:
        async with report_outages():
            await self._client.put_object(bucket=self._bucket, key=key, body=content)

    async def create_upload_link(
        self, key: str, size_bytes: int, sha256: bytes, lifetime: timedelta
    ) -> UploadLink:
        checksum = b64encode(sha256).decode()

        url = self._link_signer.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentLength": size_bytes,
                "ChecksumSHA256": checksum,
            },
            ExpiresIn=int(lifetime.total_seconds()),
        )

        return UploadLink(url, {"x-amz-checksum-sha256": checksum})

    async def create_download_link(self, key: str, content_type: str, lifetime: timedelta) -> str:
        return self._link_signer.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentType": content_type,
            },
            ExpiresIn=int(lifetime.total_seconds()),
        )

    async def read(self, key: str) -> bytes:
        async with report_outages():
            _, content = await self._get_object(key)

        return content

    async def read_start(self, key: str, length: int) -> FileStart:
        async with report_outages():
            response, content = await self._get_object(key, byte_range=f"bytes=0-{length - 1}")

        if response.content_range is None:
            return FileStart(content, len(content))

        return FileStart(content, int(response.content_range.rpartition("/")[2]))

    async def delete(self, key: str) -> None:
        async with report_outages():
            await self._client.delete_object(bucket=self._bucket, key=key)

    async def _get_object(
        self, key: str, byte_range: str | None = None
    ) -> tuple[GetObjectOutput, bytes]:
        """
        Return an object with its content, or with the given range of it.

        Raises:
            StoredFileNotFoundError: There is no such object.
        """

        try:
            response = await self._client.get_object(bucket=self._bucket, key=key, range=byte_range)
        except NoSuchKey as error:
            raise StoredFileNotFoundError from error

        body = AsyncBytesReader(response.body)

        try:
            return response, await body.read()
        finally:
            await body.close()


@asynccontextmanager
async def open_s3_file_storage(
    endpoint_url: str | None,
    region: str,
    bucket: str,
    access_key_id: str,
    secret_access_key: str,
) -> AsyncGenerator[S3FileStorage]:
    """
    Keep a file storage open that connects when it is first used.

    Args:
        endpoint_url: Address of a server that is compatible with S3, or None for AWS itself.
            Browsers must be able to reach it too, because the links point there.
        region: AWS region of the bucket.
        bucket: Name of the bucket, which must exist.
        access_key_id: Public part of the credentials.
        secret_access_key: Secret part of the credentials.
    """

    link_signer = await asyncio.to_thread(
        botocore.session.get_session().create_client,
        "s3",
        endpoint_url=endpoint_url,
        region_name=region,
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "virtual" if endpoint_url is None else "path"},
        ),
    )

    http_config = HTTPClientConfiguration(connect_timeout=CONNECT_TIMEOUT.total_seconds())

    async with AIOHTTPClient(client_config=http_config) as http_client:
        config = await AsyncS3Config.resolve(
            endpoint_uri=endpoint_url,
            region=region,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            force_path_style=endpoint_url is not None,
            transport=http_client,
        )

        yield S3FileStorage(AsyncS3Client(config=config), link_signer, bucket)


@asynccontextmanager
async def report_outages() -> AsyncGenerator[None]:
    """
    Limit the time of an operation and turn an outage into the error that `FileStorage` promises.

    Raises:
        FileStorageUnavailableError: S3 could not be reached, failed or did not reply in time.
    """

    try:
        async with asyncio.timeout(OPERATION_TIMEOUT.total_seconds()):
            yield
    except (SmithyError, ClientError, TimeoutError) as error:
        if not is_outage(error):
            raise

        raise FileStorageUnavailableError from error


def is_outage(error: Exception) -> bool:
    """Return whether the same request could succeed later."""

    if isinstance(error, CallError):
        return error.fault == "server" or error.is_throttling_error or error.is_timeout_error

    if isinstance(error, SmithyError):
        return isinstance(error.__cause__, ClientError)

    return True
