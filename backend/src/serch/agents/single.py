from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from serch.agents.middleware import MAX_TOOL_CALLS, create_common_middleware, create_tool_call_limit
from serch.agents.prompts import ANSWER_RULES
from serch.agents.tools import AGENT_TOOLS

SYSTEM_PROMPT = f"""\
You help the user research a topic.

{ANSWER_RULES}"""


def build_single_graph(
    model: BaseChatModel, checkpointer: BaseCheckpointSaver | None = None
) -> CompiledStateGraph:
    """Build the `single` workflow, in which one agent with tools answers the question."""

    return create_agent(
        model,
        tools=AGENT_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=[*create_common_middleware(), create_tool_call_limit(MAX_TOOL_CALLS)],
        checkpointer=checkpointer,
    )
