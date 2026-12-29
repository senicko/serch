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

MAX_MODEL_CALLS = 35
"""More than `MAX_TOOL_CALLS`, so that an agent without tools left can still answer."""

MAX_TOOL_CALLS = 30

logger = logging.getLogger(__name__)


def describe_tool_error(error: Exception, request: ToolCallRequest) -> str:
    """
    Describe a failed tool call to the model.

    Returns:
        The message of a `ToolException`, or a general message for any other error.
    """

    if isinstance(error, ToolException):
        return str(error)

    logger.error("Tool %s failed", request.tool_call["name"], exc_info=error)

    return "This tool failed. Continue without it and tell the user what is missing."


def create_common_middleware() -> list[AgentMiddleware[Any, None, Any]]:
    """Create the middleware that every agent uses to handle errors and limit its model calls."""

    return [
        ModelRetryMiddleware(max_retries=2, on_failure="error"),
        ToolErrorMiddleware(describe_tool_error),
        ModelCallLimitMiddleware(thread_limit=MAX_MODEL_CALLS, exit_behavior="error"),
    ]


def create_tool_call_limit(
    max_calls: int, tool_name: str | None = None
) -> AgentMiddleware[Any, None, Any]:
    """
    Create a limit on how often an agent can call its tools.

    Args:
        max_calls: How many calls are allowed. Any further call gets an error result.
        tool_name: The tool to limit, or None to limit all tools together.
    """

    return ToolCallLimitMiddleware(tool_name=tool_name, thread_limit=max_calls)
