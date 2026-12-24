from typing import Literal

from ag_ui.core import (
    PROTOCOL_VERSION,
    BaseEvent,
    RunErrorEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunFinishedSuccessOutcome,
    RunStartedEvent,
)

from serch.domain.runs.models import Run, RunEnd, RunErrorCode, RunEvent

ERROR_MESSAGES: dict[RunErrorCode, str] = {
    "run-failed": "Something went wrong while answering. Ask the question again.",
    "run-timed-out": "The answer took too long. Ask a narrower question.",
    "too-many-attempts": "The answer was interrupted several times. Ask the question again.",
    "workflow-unavailable": "This research method is no longer available. Ask the question again.",
}


def build_started_event(run: Run) -> RunStartedEvent:
    """Return the event that every stream of a run begins with."""

    return RunStartedEvent(
        thread_id=str(run.chat_id), run_id=str(run.id), protocol_version=PROTOCOL_VERSION
    )


def build_finished_event(run: Run, status: Literal["completed", "cancelled"]) -> RunFinishedEvent:
    """Return the last event of a run that did not fail."""

    outcome = (
        RunFinishedSuccessOutcome() if status == "completed" else RunFinishedCancelledOutcome()
    )

    return RunFinishedEvent(thread_id=str(run.chat_id), run_id=str(run.id), outcome=outcome)


def build_error_event(error_code: RunErrorCode) -> RunErrorEvent:
    """Return the last event of a run that failed."""

    return RunErrorEvent(message=ERROR_MESSAGES[error_code], code=error_code)


def build_last_event(run: Run, end: RunEnd) -> RunFinishedEvent | RunErrorEvent:
    """Return the last event of a run that ended in the given way."""

    if end.status == "failed":
        return build_error_event(end.error_code or "run-failed")

    return build_finished_event(run, end.status)


def dump_event(event: BaseEvent) -> RunEvent:
    """Return the event as JSON. Fields without a value are left out."""

    return event.model_dump(mode="json", by_alias=True)
