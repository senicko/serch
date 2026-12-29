from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from serch.domain.projects.models import Message

type RunStatus = Literal["queued", "running", "completed", "interrupted", "cancelled", "failed"]
type RunErrorCode = Literal[
    "run-failed", "run-timed-out", "too-many-attempts", "workflow-unavailable"
]
"""Why a run failed, as a code whose meaning never changes for clients."""

type RunEvent = dict[str, Any]
"""An AG-UI event as JSON."""


@dataclass(frozen=True)
class Workflow:
    """A research method and the version of its graph."""

    name: str
    version: int


@dataclass(frozen=True)
class Run:
    """The work on one question, from start to end."""

    id: UUID
    chat_id: UUID
    project_id: UUID
    graph_thread_id: UUID
    """ID of the run that asked the question, which is this run unless it continues another one."""

    workflow: str
    workflow_version: int
    status: RunStatus
    attempt: int
    """How many workers have claimed the run. Only the latest one may change it."""


@dataclass(frozen=True)
class RunEnd:
    """How a run ended."""

    status: Literal["completed", "cancelled", "failed"]
    error_code: RunErrorCode | None
    """Set only if the run failed."""

    events: list[RunEvent] | None
    """All events of the run, or None if it ended without a worker that could save them."""


@dataclass(frozen=True)
class RunWithMessages:
    """A run as the chat page shows it."""

    id: UUID
    status: RunStatus
    error_code: RunErrorCode | None
    created_at: datetime
    messages: list[Message]
    """The question, then the answer if the run has completed."""
