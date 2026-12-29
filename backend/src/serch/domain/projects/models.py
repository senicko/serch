from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

type DocumentStatus = Literal[
    "uploading", "queued", "processing", "searchable", "complete", "failed"
]
type DocumentErrorCode = Literal[
    "unreadable-document", "no-text", "parsing-timed-out", "too-many-attempts"
]
type MessageRole = Literal["user", "assistant"]


@dataclass(frozen=True)
class Project:
    id: UUID
    name: str
    created_at: datetime


@dataclass(frozen=True)
class Chat:
    id: UUID
    project_id: UUID
    title: str
    is_title_pending: bool
    """Whether a model will soon replace the title, which is the beginning of the question."""

    created_at: datetime


@dataclass(frozen=True)
class Document:
    """An uploaded file and how far its ingestion has come."""

    id: UUID
    project_id: UUID
    file_name: str
    size_bytes: int
    status: DocumentStatus
    error_code: DocumentErrorCode | None
    """Why the ingestion failed, or None if it did not."""
    created_at: datetime


@dataclass(frozen=True)
class Message:
    """A question from the user or a final answer."""

    id: UUID
    role: MessageRole
    content: str
    citations: list[str]
    """IDs of the cited chunks."""
