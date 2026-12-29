from collections.abc import Iterable
from typing import Any
from uuid import uuid4

from ag_ui.core import (
    BaseEvent,
    SubagentErrorEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    ToolCallResultEvent,
)
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langgraph.types import MessagesStreamPart

from serch.agents.ag_ui.open_message import OpenMessage
from serch.agents.citations import CitationFinder

READ_CHUNKS_KEY = "serch.readChunks"
"""Metadata on a tool result with the IDs of the chunks that it shows to the agent."""


class AgUiMapper:
    """Turns the stream of a graph into AG-UI events, for one attempt of a run."""

    def __init__(self, citation_finder: CitationFinder) -> None:
        """
        Args:
            citation_finder: Knows the chunks that earlier attempts have read, and learns those that
                this one reads.
        """

        self._citation_finder = citation_finder
        self._researcher_ids: dict[str, str] = {}
        """The subagent run ID of each researcher at work, by the `research` call it works on."""

        self._open_messages: dict[str | None, OpenMessage] = {}
        """The message each agent is writing, by subagent run ID. The coordinator's is None."""

    def map_part(self, part: MessagesStreamPart) -> list[BaseEvent]:
        """
        Return the events for the next part of the stream, if there are any.

        Args:
            part: A part of `graph.astream` with `stream_mode="messages"`, `subgraphs=True` and
                `version="v2"`.
        """

        message, metadata = part["data"]
        research_call_id = metadata.get("research_tool_call_id")
        events: list[BaseEvent] = []

        if research_call_id is not None and research_call_id not in self._researcher_ids:
            events.append(self._start_researcher(research_call_id, metadata["research_question"]))

        subagent_run_id = self._researcher_ids.get(research_call_id)

        if isinstance(message, AIMessage):
            events += self._map_message(message, subagent_run_id)
        elif isinstance(message, ToolMessage):
            self._citation_finder.add_read_chunks(message.artifact or [])
            events += self._end_researcher(message)
            events.append(build_tool_result_event(message, subagent_run_id))

        return events

    def _map_message(self, message: AIMessage, subagent_run_id: str | None) -> list[BaseEvent]:
        chunk = message if isinstance(message, AIMessageChunk) else convert_to_chunk(message)
        open_message = self._open_messages.get(subagent_run_id)
        events: list[BaseEvent] = []

        if open_message is None or open_message.id != chunk.id:
            events += self._close_message(subagent_run_id, is_discarded=True)
            open_message = OpenMessage(str(chunk.id), subagent_run_id, self._citation_finder)
            self._open_messages[subagent_run_id] = open_message

        events += open_message.add_chunk(chunk)

        if chunk.chunk_position == "last":
            events += self._close_message(subagent_run_id, is_discarded=False)

        return events

    def _close_message(self, subagent_run_id: str | None, *, is_discarded: bool) -> list[BaseEvent]:
        open_message = self._open_messages.pop(subagent_run_id, None)
        return open_message.close(is_discarded=is_discarded) if open_message else []

    def _start_researcher(self, research_call_id: str, question: str) -> BaseEvent:
        subagent_run_id = str(uuid4())
        self._researcher_ids[research_call_id] = subagent_run_id

        return SubagentStartedEvent(
            subagent_run_id=subagent_run_id,
            name="researcher",
            description=question,
            parent_tool_call_id=research_call_id,
        )

    def _end_researcher(self, result: ToolMessage) -> list[BaseEvent]:
        """Return the events that end the researcher with this result, if it is from one."""

        subagent_run_id = self._researcher_ids.pop(result.tool_call_id, None)
        if subagent_run_id is None:
            return []

        events = self._close_message(subagent_run_id, is_discarded=False)

        if result.status == "error":
            events.append(
                SubagentErrorEvent(
                    subagent_run_id=subagent_run_id,
                    message="Failed before it finished.",
                    code="failed",
                )
            )
        else:
            events.append(SubagentFinishedEvent(subagent_run_id=subagent_run_id))

        return events


def build_tool_result_event(message: ToolMessage, subagent_run_id: str | None) -> BaseEvent:
    """Return the event for the result of a tool call."""

    metadata: dict[str, Any] = {}

    if message.status == "error":
        metadata["serch.isError"] = True

    if message.artifact:
        metadata[READ_CHUNKS_KEY] = message.artifact

    return ToolCallResultEvent(
        message_id=str(message.id),
        tool_call_id=message.tool_call_id,
        content=message.text,
        role="tool",
        subagent_run_id=subagent_run_id,
        metadata=metadata or None,
    )


def list_read_chunks(events: Iterable[BaseEvent]) -> list[str]:
    """Return the IDs of the chunks that the tool results among the events show."""

    return [
        chunk_id
        for event in events
        if isinstance(event, ToolCallResultEvent)
        for chunk_id in (event.metadata or {}).get(READ_CHUNKS_KEY, [])
    ]


def convert_to_chunk(message: AIMessage) -> AIMessageChunk:
    """Return a whole message as a chunk that is both the first and the last."""

    return AIMessageChunk(
        id=message.id,
        content=message.content,
        additional_kwargs=message.additional_kwargs,
        response_metadata=message.response_metadata,
        tool_calls=message.tool_calls,
        chunk_position="last",
    )
