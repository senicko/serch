from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol


@dataclass(frozen=True)
class UploadLink:
    """Lets anyone who has it upload one file, straight to the storage and without a login."""

    url: str
    """Where to send the content, with the method PUT."""
    headers: Mapping[str, str]
    """Headers that the request must have."""


@dataclass(frozen=True)
class FileStart:
    """The first bytes of a file, and the size of the whole file."""

    content: bytes
    size_bytes: int


class FileStorage(Protocol):
    """
    Files that all processes share, each stored under a key such as `documents/<id>/original.pdf`.

    Every method raises `FileStorageUnavailableError` if the storage cannot be reached.
    """

    async def save(self, key: str, content: bytes) -> None:
        """Store a file, replacing the one that has the same key."""
        ...

    async def create_upload_link(
        self, key: str, size_bytes: int, sha256: bytes, lifetime: timedelta
    ) -> UploadLink:
        """
        Create a link that accepts only the described file.

        Args:
            key: Where the file will be stored.
            size_bytes: Size of the file.
            sha256: SHA-256 hash of the file.
            lifetime: How long an upload may be started.
        """
        ...

    async def create_download_link(self, key: str, content_type: str, lifetime: timedelta) -> str:
        """
        Return a URL from which anyone can download a file without a login.

        Args:
            key: Where the file is stored.
            content_type: What the storage tells browsers that the file contains.
            lifetime: How long a download may be started.
        """
        ...

    async def read(self, key: str) -> bytes:
        """
        Return the content of a file.

        Raises:
            StoredFileNotFoundError: There is no such file.
        """
        ...

    async def read_start(self, key: str, length: int) -> FileStart:
        """
        Return up to `length` bytes from the start of a file that is not empty.

        Raises:
            StoredFileNotFoundError: There is no such file.
        """
        ...

    async def delete(self, key: str) -> None:
        """Delete a file if it exists."""
        ...
