from contextlib import aclosing
from typing import Any

from ag_ui.core import BaseEvent
from langgraph.graph.state import CompiledStateGraph

from serch.agents.ag_ui import AgUiMapper
from serch.agents.citations import CitationFinder
from tests.unit.support.scripted_model import ScriptedChatModel

CONFIG: Any = {"configurable": {"thread_id": "graph-thread"}}


async def stream_events(
    graph: CompiledStateGraph,
    model: ScriptedChatModel,
    question: str | None,
    stop_after: str | None = None,
) -> list[BaseEvent]:
    """
    Run a graph like a worker does and return its AG-UI events.

    Args:
        graph: A graph that uses `model` and has a checkpointer.
        model: The model, which learns what has arrived.
        question: The question, or None to continue from the last checkpoint.
        stop_after: Cancels the graph as soon as this text has arrived.
    """

    graph_input: Any = (
        {
            "messages": [
                {
                    "role": "user",
                    "content": question,
                }
            ]
        }
        if question
        else None
    )

    mapper = AgUiMapper(CitationFinder())
    events: list[BaseEvent] = []

    parts: Any = graph.astream(
        graph_input,
        CONFIG,
        stream_mode="messages",
        subgraphs=True,
        version="v2",
        durability="sync",
    )

    async with aclosing(parts):
        async for part in parts:
            for event in mapper.map_part(part):
                events.append(event)
                arrived = getattr(event, "delta", None) or getattr(event, "content", None)

                if arrived:
                    model.seen[arrived].set()

                    if arrived == stop_after:
                        return events

    return events
