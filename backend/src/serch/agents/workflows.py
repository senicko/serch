from collections.abc import Callable

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from serch.agents.research import build_research_graph
from serch.agents.single import build_single_graph
from serch.domain.runs.models import Run, Workflow
from serch.domain.runs.workflows import RESEARCH, SINGLE

GRAPH_BUILDERS: dict[
    Workflow, Callable[[BaseChatModel, BaseCheckpointSaver], CompiledStateGraph]
] = {
    SINGLE: build_single_graph,
    RESEARCH: build_research_graph,
}


class WorkflowUnavailableError(Exception):
    """The workflow of a run, or its version, no longer exists."""


def build_graph(
    run: Run, model: BaseChatModel, checkpointer: BaseCheckpointSaver
) -> CompiledStateGraph:
    """
    Build the graph that works on a run.

    Raises:
        WorkflowUnavailableError: There is no graph for the workflow and version of the run.
    """

    workflow = Workflow(run.workflow, run.workflow_version)
    build = GRAPH_BUILDERS.get(workflow)
    if build is None:
        raise WorkflowUnavailableError(f"{workflow.name} version {workflow.version}")

    return build(model, checkpointer)
