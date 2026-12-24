from langchain.agents import create_agent
from langchain.agents.middleware import ModelRetryMiddleware
from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

SYSTEM_PROMPT = """\
You help the user research a topic. Answer in the language of the question, in Markdown.
Be concise. Use Latex for mathematical notation.
If you do not know something, say so instead of guessing.
"""


def build_single_graph(model: BaseChatModel) -> CompiledStateGraph:
    """
    Build the `single` workflow, in which one agent answers the question.

    A failed model call is repeated twice. If it still fails, running the graph raises its error.
    """

    return create_agent(
        model,
        system_prompt=SYSTEM_PROMPT,
        middleware=[ModelRetryMiddleware(max_retries=2, on_failure="error")],
    )
