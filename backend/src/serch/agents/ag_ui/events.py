from collections.abc import Sequence

from ag_ui.core import (
    BaseEvent,
    ReasoningEndEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    SubagentErrorEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
)

DISCARDED = {"serch.discarded": True}
"""Metadata on the end of an item that another attempt of the same model call replaces."""

type DeltaEvent = TextMessageContentEvent | ReasoningMessageContentEvent | ToolCallArgsEvent


def close_open_items(events: Sequence[BaseEvent], *, is_discarded: bool) -> list[BaseEvent]:
    """
    Return the events that close everything that `events` leave open, the innermost first.

    Args:
        events: The events of a run so far.
        is_discarded: Whether another attempt replaces the open messages and tool calls. Clients
            then hide them.
    """

    metadata = DISCARDED if is_discarded else None
    closing_events: dict[tuple[str, str], BaseEvent] = {}

    for event in events:
        match event:
            case TextMessageStartEvent(message_id=item_id, subagent_run_id=owner):
                closing_events["text", item_id] = TextMessageEndEvent(
                    message_id=item_id, subagent_run_id=owner, metadata=metadata
                )
            case ReasoningStartEvent(message_id=item_id, subagent_run_id=owner):
                closing_events["reasoning", item_id] = ReasoningEndEvent(
                    message_id=item_id, subagent_run_id=owner
                )
            case ReasoningMessageStartEvent(message_id=item_id, subagent_run_id=owner):
                closing_events["reasoning message", item_id] = ReasoningMessageEndEvent(
                    message_id=item_id, subagent_run_id=owner, metadata=metadata
                )
            case ToolCallStartEvent(tool_call_id=item_id, subagent_run_id=owner):
                closing_events["tool call", item_id] = ToolCallEndEvent(
                    tool_call_id=item_id, subagent_run_id=owner, metadata=metadata
                )
            case SubagentStartedEvent(subagent_run_id=item_id):
                closing_events["researcher", item_id] = SubagentErrorEvent(
                    subagent_run_id=item_id, message="Stopped before it finished.", code="stopped"
                )
            case TextMessageEndEvent(message_id=item_id):
                closing_events.pop(("text", item_id), None)
            case ReasoningEndEvent(message_id=item_id):
                closing_events.pop(("reasoning", item_id), None)
            case ReasoningMessageEndEvent(message_id=item_id):
                closing_events.pop(("reasoning message", item_id), None)
            case ToolCallEndEvent(tool_call_id=item_id):
                closing_events.pop(("tool call", item_id), None)
            case (
                SubagentFinishedEvent(subagent_run_id=item_id)
                | SubagentErrorEvent(subagent_run_id=item_id)
            ):
                closing_events.pop(("researcher", item_id), None)

    return list(reversed(closing_events.values()))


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
