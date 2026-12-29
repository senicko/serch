from collections.abc import Sequence

from langchain.agents import create_agent
from langchain.tools import BaseTool, ToolRuntime, tool
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from serch.agents.middleware import MAX_TOOL_CALLS, create_common_middleware, create_tool_call_limit
from serch.agents.prompts import ANSWER_RULES, DOCUMENT_RULES, MATH_RULES

MAX_RESEARCHERS = 5

COORDINATOR_PROMPT = f"""\
You answer the user's question. You can give parts of it to researchers with the `research` tool.

- Answer a simple question yourself, without researchers.
- Split a larger question into independent parts, at most {MAX_RESEARCHERS} in total. Call \
`research` for all of them in one turn, so that they run in parallel.
- Ask each researcher one short question, in one or two sentences. Begin it with the words \
that set it apart from the others.
- A researcher can search and read the same documents as you, but not the web. If a part is \
about certain documents, name their files.
- A researcher sees only the question you give it. Name everything it needs, and never refer to \
the chat or to another part.
- Then write one answer from the findings. Keep their citations in square brackets exactly as \
they are, each after the statement that it belongs to. Do not mention researchers or tools.
- The researchers have read every chunk that they cite. Rely on their findings and citations, \
and do not read those documents again to check them.
- Search or read after that only if the findings contradict each other or leave out something \
that the question asks for, and then only for that.
- If a researcher fails, answer with what you have and say what is missing.

{DOCUMENT_RULES}
{ANSWER_RULES}"""

RESEARCHER_PROMPT = f"""\
You research one question for a coordinator, who sees only your last message.

Put your findings into that message, in at most 300 words. Be precise and leave out introductions.
Write in the language of the question. You cannot search the web, so never claim that you did.
Say what you do not know instead of guessing.
{MATH_RULES}
{DOCUMENT_RULES}"""


def build_research_graph(
    model: BaseChatModel,
    tools: Sequence[BaseTool],
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Build the `research` workflow, in which a coordinator can give parts of the question away."""

    return create_agent(
        model,
        tools=[*tools, create_research_tool(model, tools)],
        system_prompt=COORDINATOR_PROMPT,
        middleware=[
            *create_common_middleware(),
            create_tool_call_limit(MAX_RESEARCHERS, "research"),
            create_tool_call_limit(MAX_TOOL_CALLS),
        ],
        checkpointer=checkpointer,
    )


def create_research_tool(model: BaseChatModel, tools: Sequence[BaseTool]) -> BaseTool:
    """Create the tool that runs a researcher and returns its last message."""

    researcher = create_agent(
        model,
        tools=tools,
        system_prompt=RESEARCHER_PROMPT,
        middleware=[*create_common_middleware(), create_tool_call_limit(MAX_TOOL_CALLS)],
        name="researcher",
    )

    @tool
    async def research(question: str, runtime: ToolRuntime) -> str:
        """
        Let a researcher work on one question and return its findings.

        Args:
            question: A question that can be understood on its own.
        """

        result = await researcher.ainvoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": question,
                    }
                ]
            },
            {
                "metadata": {
                    "research_tool_call_id": runtime.tool_call_id,
                    "research_question": question,
                }
            },
        )

        return result["messages"][-1].text

    return research
