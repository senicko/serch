import logging
from typing import Any

from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolCallLimitMiddleware,
    ToolErrorMiddleware,
)
from langchain.tools import ToolException
from langchain.tools.tool_node import ToolCallRequest

MAX_MODEL_CALLS = 15
"""More than `MAX_TOOL_CALLS`, so that an agent without tools left can still answer."""

MAX_TOOL_CALLS = 10

logger = logging.getLogger(__name__)


def describe_tool_error(error: Exception, request: ToolCallRequest) -> str:
    """
    Return what the model is told about a failed tool call.

    A tool raises `ToolException` with a message for the model. Any other error is logged, and the
    model learns only that the tool failed.
    """

    if isinstance(error, ToolException):
        return str(error)

    logger.error("Tool %s failed", request.tool_call["name"], exc_info=error)

    return "This tool failed. Continue without it and tell the user what is missing."


def create_common_middleware() -> list[AgentMiddleware[Any, None, Any]]:
    """
    Create the middleware of every agent.

    A failed model call is repeated twice, unless repeating cannot help. If it still fails, or the
    agent calls the model more than `MAX_MODEL_CALLS` times, running the graph raises an error. A
    failed tool call becomes an error result that the model can react to.
    """

    return [
        ModelRetryMiddleware(max_retries=2, on_failure="error"),
        ToolErrorMiddleware(describe_tool_error),
        ModelCallLimitMiddleware(thread_limit=MAX_MODEL_CALLS, exit_behavior="error"),
    ]


def create_tool_call_limit(
    max_calls: int, tool_name: str | None = None
) -> AgentMiddleware[Any, None, Any]:
    """
    Create a limit on the calls of one tool, or of all tools together.

    Calls above the limit get an error result, so the model can still answer with what it knows.
    """

    return ToolCallLimitMiddleware(tool_name=tool_name, thread_limit=max_calls)
