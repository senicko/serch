from ag_ui.core import (
    BaseEvent,
    ReasoningEndEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    SubagentErrorEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
)

DISCARDED = {"serch.discarded": True}
"""Metadata on the end of an item that another attempt of the same model call replaces."""

DISCARDABLE_TYPES = (TextMessageEndEvent, ReasoningMessageEndEvent, ToolCallEndEvent)


class OpenItems:
    """
    The messages, tool calls and researchers that a run has begun but not ended.

    AG-UI requires that all of them are closed before the run finishes.
    """

    def __init__(self) -> None:
        self._closing_events: dict[tuple[str, str], BaseEvent] = {}
        """For each open item its kind and ID, and the event that closes it."""

    def update(self, event: BaseEvent) -> None:
        """Take the next event of the run into account."""

        match event:
            case TextMessageStartEvent(message_id=item_id, subagent_run_id=owner):
                self._closing_events["text", item_id] = TextMessageEndEvent(
                    message_id=item_id, subagent_run_id=owner
                )
            case ReasoningStartEvent(message_id=item_id, subagent_run_id=owner):
                self._closing_events["reasoning", item_id] = ReasoningEndEvent(
                    message_id=item_id, subagent_run_id=owner
                )
            case ReasoningMessageStartEvent(message_id=item_id, subagent_run_id=owner):
                self._closing_events["reasoning message", item_id] = ReasoningMessageEndEvent(
                    message_id=item_id, subagent_run_id=owner
                )
            case ToolCallStartEvent(tool_call_id=item_id, subagent_run_id=owner):
                self._closing_events["tool call", item_id] = ToolCallEndEvent(
                    tool_call_id=item_id, subagent_run_id=owner
                )
            case SubagentStartedEvent(subagent_run_id=item_id):
                self._closing_events["researcher", item_id] = SubagentErrorEvent(
                    subagent_run_id=item_id, message="Stopped before it finished.", code="stopped"
                )
            case TextMessageEndEvent(message_id=item_id):
                self._closing_events.pop(("text", item_id), None)
            case ReasoningEndEvent(message_id=item_id):
                self._closing_events.pop(("reasoning", item_id), None)
            case ReasoningMessageEndEvent(message_id=item_id):
                self._closing_events.pop(("reasoning message", item_id), None)
            case ToolCallEndEvent(tool_call_id=item_id):
                self._closing_events.pop(("tool call", item_id), None)
            case (
                SubagentFinishedEvent(subagent_run_id=item_id)
                | SubagentErrorEvent(subagent_run_id=item_id)
            ):
                self._closing_events.pop(("researcher", item_id), None)

    def build_closing_events(self, *, is_discarded: bool) -> list[BaseEvent]:
        """
        Return the events that close everything that is open, the innermost first.

        Args:
            is_discarded: Whether another attempt replaces the open messages and tool calls. Clients
                then hide them.
        """

        return [
            event.model_copy(update={"metadata": DISCARDED})
            if is_discarded and isinstance(event, DISCARDABLE_TYPES)
            else event
            for event in reversed(self._closing_events.values())
        ]
