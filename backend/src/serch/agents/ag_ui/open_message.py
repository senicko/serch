from typing import Any

from ag_ui.core import (
    BaseEvent,
    ReasoningEndEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
)
from langchain_core.messages import AIMessageChunk, ToolCallChunk

from serch.agents.citations import CitationFinder
from serch.application.runs.open_items import DISCARDED


class OpenMessage:
    """Turns a message of an agent into AG-UI events while it arrives."""

    def __init__(
        self, message_id: str, subagent_run_id: str | None, citation_finder: CitationFinder
    ) -> None:
        self.id = message_id
        self._citation_finder = citation_finder
        self._text = ""
        self._owner_fields: dict[str, Any] = {"subagent_run_id": subagent_run_id}

        self._text_fields: dict[str, Any] = {
            "message_id": message_id,
            **self._owner_fields,
        }

        self._reasoning_fields: dict[str, Any] = {}
        self._reasoning_count = 0
        self._is_text_open = False
        self._is_reasoning_open = False
        self._tool_call_ids: dict[int | str | None, str] = {}
        """The open tool calls, by the index that the chunks of one call share."""

    def add_chunk(self, chunk: AIMessageChunk) -> list[BaseEvent]:
        """Return the events for the next chunk of the message."""

        events: list[BaseEvent] = []

        if reasoning := get_reasoning(chunk):
            events += self._add_reasoning(reasoning)

        if chunk.text:
            events += self._close_reasoning()
            events += self._add_text(chunk.text)

        for tool_call_chunk in chunk.tool_call_chunks:
            events += self._close_reasoning()
            events += self._add_tool_call_chunk(tool_call_chunk)

        return events

    def close(self, *, is_discarded: bool) -> list[BaseEvent]:
        """
        End the message and return the events that close its text, reasoning and tool calls.

        Args:
            is_discarded: Whether the model call broke off and another attempt replaces the message.
        """

        metadata = DISCARDED if is_discarded else None
        events = self._close_reasoning(metadata)

        if self._is_text_open:
            citations = self._citation_finder.find_citations(self._text)
            text_metadata = metadata or ({"serch.citations": citations} if citations else None)
            events.append(TextMessageEndEvent(**self._text_fields, metadata=text_metadata))

        for tool_call_id in self._tool_call_ids.values():
            events.append(
                ToolCallEndEvent(tool_call_id=tool_call_id, metadata=metadata, **self._owner_fields)
            )

        return events

    def _add_reasoning(self, delta: str) -> list[BaseEvent]:
        events: list[BaseEvent] = []

        if not self._is_reasoning_open:
            self._is_reasoning_open = True
            self._reasoning_count += 1
            self._reasoning_fields = {
                "message_id": f"{self.id}-reasoning-{self._reasoning_count}",
                **self._owner_fields,
            }
            events.append(ReasoningStartEvent(**self._reasoning_fields))
            events.append(ReasoningMessageStartEvent(**self._reasoning_fields))

        events.append(ReasoningMessageContentEvent(**self._reasoning_fields, delta=delta))

        return events

    def _close_reasoning(self, metadata: dict[str, Any] | None = None) -> list[BaseEvent]:
        if not self._is_reasoning_open:
            return []

        self._is_reasoning_open = False

        return [
            ReasoningMessageEndEvent(**self._reasoning_fields, metadata=metadata),
            ReasoningEndEvent(**self._reasoning_fields),
        ]

    def _add_text(self, delta: str) -> list[BaseEvent]:
        events: list[BaseEvent] = []

        if not self._is_text_open:
            self._is_text_open = True
            events.append(TextMessageStartEvent(**self._text_fields, role="assistant"))

        self._text += delta
        events.append(TextMessageContentEvent(**self._text_fields, delta=delta))

        return events

    def _add_tool_call_chunk(self, chunk: ToolCallChunk) -> list[BaseEvent]:
        key = chunk["id"] if chunk["index"] is None else chunk["index"]
        events: list[BaseEvent] = []

        if key not in self._tool_call_ids:
            self._tool_call_ids[key] = chunk["id"] or ""
            events.append(
                ToolCallStartEvent(
                    tool_call_id=self._tool_call_ids[key],
                    tool_call_name=chunk["name"] or "",
                    parent_message_id=self.id,
                    **self._owner_fields,
                )
            )

        if chunk["args"]:
            events.append(
                ToolCallArgsEvent(
                    tool_call_id=self._tool_call_ids[key], delta=chunk["args"], **self._owner_fields
                )
            )

        return events


def get_reasoning(chunk: AIMessageChunk) -> str:
    """Return the reasoning in a chunk, or an empty string if there is none."""

    return "".join(
        block.get("reasoning", "") for block in chunk.content_blocks if block["type"] == "reasoning"
    )
