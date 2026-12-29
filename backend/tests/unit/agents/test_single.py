import pytest
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.messages import ToolMessage

from serch.agents.single import build_single_graph
from serch.agents.tools.dates import get_current_time
from tests.unit.support.scripted_model import ScriptedChatModel, Turn, text, tool_call

QUESTION = "Why?"

GRAPH_INPUT = {
    "messages": [
        {
            "role": "user",
            "content": QUESTION,
        }
    ]
}


def create_model(*turns: Turn) -> ScriptedChatModel:
    return ScriptedChatModel(script={QUESTION: list(turns)})


def ask_for_time(call_number: int) -> Turn:
    return [tool_call("get_current_time", f"call-{call_number}", '{"timezone": "UTC"}')]


async def test_answer_survives_two_failed_model_calls() -> None:
    model = create_model([ConnectionError()], [ConnectionError()], [text("Because.")])
    result = await build_single_graph(model, [get_current_time]).ainvoke(GRAPH_INPUT)
    assert result["messages"][-1].text == "Because."


async def test_lasting_failure_is_an_error_and_not_an_answer() -> None:
    failures: list[Turn] = [[ConnectionError("Provider is down")]] * 3
    model = create_model(*failures, [text("Too late.")])

    with pytest.raises(ConnectionError, match="Provider is down"):
        await build_single_graph(model, [get_current_time]).ainvoke(GRAPH_INPUT)


async def test_agent_answers_after_its_last_allowed_tool_call() -> None:
    model = create_model(*[ask_for_time(number) for number in range(31)], [text("Because.")])
    result = await build_single_graph(model, [get_current_time]).ainvoke(GRAPH_INPUT)

    tool_results = [m.status for m in result["messages"] if isinstance(m, ToolMessage)]
    assert tool_results == ["success"] * 30 + ["error"]
    assert result["messages"][-1].text == "Because."


async def test_agent_that_never_answers_is_an_error_and_not_an_answer() -> None:
    model = create_model(*[ask_for_time(number) for number in range(40)])

    with pytest.raises(ModelCallLimitExceededError):
        await build_single_graph(model, [get_current_time]).ainvoke(GRAPH_INPUT)

    assert len(model.requests) == 35
