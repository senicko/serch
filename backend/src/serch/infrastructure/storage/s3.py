import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta

from aiohttp import ClientError
from aws_sdk_s3 import AsyncS3Client, AsyncS3Config
from aws_sdk_s3.models import NoSuchKey
from smithy_core.aio.types import AsyncBytesReader
from smithy_core.exceptions import CallError, SmithyError

from serch.domain.files.errors import FileStorageUnavailableError, StoredFileNotFoundError

CONNECT_TIMEOUT = timedelta(seconds=5)
"""How long one attempt may take to connect."""

OPERATION_TIMEOUT = timedelta(minutes=1)
"""How long saving, reading or deleting one file may take, including repeated attempts."""


async def create_s3_client(
    endpoint_url: str | None, region: str, access_key_id: str, secret_access_key: str
) -> AsyncS3Client:
    """
    Create the client for `S3FileStorage`.

    Args:
        endpoint_url: Address of a server that is compatible with S3, or None for AWS itself.
        region: AWS region of the bucket.
        access_key_id: Public part of the credentials.
        secret_access_key: Secret part of the credentials.

    Returns:
        A client that connects when it is first used, and that the caller closes.
    """

    config = await AsyncS3Config.resolve(
        endpoint_uri=endpoint_url,
        region=region,
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        force_path_style=endpoint_url is not None,
        connect_timeout=CONNECT_TIMEOUT.total_seconds(),
    )

    return AsyncS3Client(config=config)


class S3FileStorage:
    """File storage that keeps every file as an object in one S3 bucket."""

    def __init__(self, client: AsyncS3Client, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    async def save(self, key: str, content: bytes) -> None:
        async with report_outages():
            await self._client.put_object(bucket=self._bucket, key=key, body=content)

    async def read(self, key: str) -> bytes:
        async with report_outages():
            try:
                response = await self._client.get_object(bucket=self._bucket, key=key)
            except NoSuchKey as error:
                raise StoredFileNotFoundError from error

            body = AsyncBytesReader(response.body)

            try:
                return await body.read()
            finally:
                await body.close()

    async def delete(self, key: str) -> None:
        async with report_outages():
            await self._client.delete_object(bucket=self._bucket, key=key)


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
