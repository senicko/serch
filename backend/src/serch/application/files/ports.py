from typing import Protocol


class FileStorage(Protocol):
    """
    Files that all processes share, each stored under a key such as `documents/<id>/original.pdf`.

    Every method raises `FileStorageUnavailableError` if the storage cannot be reached.
    """

    async def save(self, key: str, content: bytes) -> None:
        """Store a file, replacing the one that has the same key."""
        ...

    async def read(self, key: str) -> bytes:
        """
        Return the content of a file.

        Raises:
            StoredFileNotFoundError: There is no such file.
        """
        ...

    async def delete(self, key: str) -> None:
        """Delete a file if it exists."""
        ...
