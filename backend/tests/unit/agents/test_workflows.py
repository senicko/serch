from dataclasses import replace
from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from serch.agents.workflows import WorkflowUnavailableError, build_graph
from serch.domain.runs.models import Run
from tests.unit.support.scripted_model import ScriptedChatModel

RUN = Run(
    id=uuid4(),
    chat_id=uuid4(),
    project_id=uuid4(),
    graph_thread_id=uuid4(),
    workflow="research",
    workflow_version=1,
    status="running",
    attempt=1,
)


@pytest.mark.parametrize("change", [{"workflow": "planned"}, {"workflow_version": 2}])
def test_run_of_another_workflow_version_is_refused(change: dict[str, str | int]) -> None:
    with pytest.raises(WorkflowUnavailableError):
        build_graph(replace(RUN, **change), ScriptedChatModel(script={}), [], InMemorySaver())
