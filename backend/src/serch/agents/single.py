from collections.abc import Sequence

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from serch.agents.middleware import MAX_TOOL_CALLS, create_common_middleware, create_tool_call_limit
from serch.agents.prompts import ANSWER_RULES, DOCUMENT_RULES

SYSTEM_PROMPT = f"""\
You help the user research a topic.

{DOCUMENT_RULES}
{ANSWER_RULES}"""


def build_single_graph(
    model: BaseChatModel,
    tools: Sequence[BaseTool],
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Build the `single` workflow, in which one agent with tools answers the question."""

    return create_agent(
        model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        middleware=[*create_common_middleware(), create_tool_call_limit(MAX_TOOL_CALLS)],
        checkpointer=checkpointer,
    )
