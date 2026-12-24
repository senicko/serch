# ruff: noqa: ANN401
import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.chat_models import agenerate_from_stream
from langchain_core.messages import AIMessageChunk, BaseMessage, ToolCallChunk
from langchain_core.outputs import ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from pydantic import Field


@dataclass(frozen=True)
class After:
    """Waits until the reader of the stream has seen a text. This fixes the order of agents."""

    text: str


type Turn = list[AIMessageChunk | After | Exception]
"""What the model streams in one call. An exception breaks the call off."""


class ScriptedChatModel(BaseChatModel):
    """
    A fake model that streams prepared turns.

    Agents that work in parallel share one model, so the script lists the turns of each agent by the
    first user message that the agent has.
    """

    script: dict[str, list[Any]]
    requests: list[list[BaseMessage]] = Field(default_factory=list)
    """The messages that the model got in each call so far."""

    seen: Any = Field(default_factory=lambda: defaultdict(asyncio.Event))
    """For each text, an event that the reader of the stream sets once the text has arrived."""

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **kwargs: Any) -> Runnable[Any, Any]:
        return self

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:
        raise NotImplementedError("Use the async methods")

    async def _agenerate(
        self, messages: list[BaseMessage], *args: Any, **kwargs: Any
    ) -> ChatResult:
        return await agenerate_from_stream(self._astream(messages))

    async def _astream(
        self,
        messages: list[BaseMessage],
        *args: Any,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        self.requests.append(messages)
        question = next(message.text for message in messages if message.type == "human")

        for step in self.script[question].pop(0):
            if isinstance(step, Exception):
                raise step

            if isinstance(step, After):
                await self.seen[step.text].wait()
            else:
                yield ChatGenerationChunk(message=step.model_copy())


def text(content: str) -> AIMessageChunk:
    return AIMessageChunk(content=content)


def reasoning(content: str) -> AIMessageChunk:
    """Return reasoning in the form in which `ChatOpenRouter` streams it."""

    return AIMessageChunk(content="", additional_kwargs={"reasoning_content": content})


def tool_call(name: str, call_id: str, args: str, index: int = 0) -> AIMessageChunk:
    """Return the first piece of a tool call, or a complete one."""

    chunk = ToolCallChunk(name=name, args=args, id=call_id, index=index)
    return AIMessageChunk(content="", tool_call_chunks=[chunk])


def more_args(args: str, index: int = 0) -> AIMessageChunk:
    """Return a later piece of the tool call with the same index."""

    chunk = ToolCallChunk(name=None, args=args, id=None, index=index)
    return AIMessageChunk(content="", tool_call_chunks=[chunk])
