class StoredFileNotFoundError(Exception):
    """No file is stored under this key."""


class FileStorageUnavailableError(Exception):
    """Files cannot be read or written at the moment."""
