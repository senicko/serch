from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

type RunStatus = Literal["queued", "running", "completed", "interrupted", "cancelled", "failed"]
type RunErrorCode = Literal[
    "run-failed", "run-timed-out", "too-many-attempts", "workflow-unavailable"
]
"""Why a run failed. Clients decide by it, so a code never changes its meaning."""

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
    graph_thread_id: UUID
    """ID of the run that asked the question. It is the run's own ID unless it continues another."""

    workflow: str
    workflow_version: int
    status: RunStatus
    attempt: int
    """How many workers have claimed the run. Only the latest one may change it."""
