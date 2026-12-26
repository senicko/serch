from collections.abc import Sequence

from ag_ui.core import (
    BaseEvent,
    ReasoningMessageContentEvent,
    TextMessageContentEvent,
    ToolCallArgsEvent,
)

type DeltaEvent = TextMessageContentEvent | ReasoningMessageContentEvent | ToolCallArgsEvent


def merge_deltas(events: Sequence[BaseEvent]) -> list[BaseEvent]:
    """
    Join the deltas of each message, reasoning message and tool call into one event.

    The joined event takes the place of the first delta. It has the metadata of all its deltas, and
    the latest value of a key counts.
    """

    merged: list[BaseEvent] = []
    joined: dict[tuple[str, str], DeltaEvent] = {}

    for event in events:
        match event:
            case TextMessageContentEvent() | ReasoningMessageContentEvent():
                key = (event.type, event.message_id)
            case ToolCallArgsEvent():
                key = (event.type, event.tool_call_id)
            case _:
                merged.append(event)
                continue

        if key in joined:
            joined[key].delta += event.delta
            joined[key].metadata = {
                **(joined[key].metadata or {}),
                **(event.metadata or {}),
            } or None
        else:
            joined[key] = event.model_copy()
            merged.append(joined[key])

    return merged
