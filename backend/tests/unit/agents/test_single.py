from collections.abc import Iterator
from unittest.mock import AsyncMock

import pytest
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from serch.agents.single import build_single_graph

GRAPH_INPUT = {"messages": [{"role": "user", "content": "Why?"}]}


def reply(outcome: str | Exception) -> AIMessage:
    if isinstance(outcome, Exception):
        raise outcome

    return AIMessage(outcome)


def create_fake_model(*outcomes: str | Exception) -> GenericFakeChatModel:
    """Create a model that answers or fails once for each outcome, in order."""

    replies: Iterator[AIMessage] = map(reply, outcomes)
    return GenericFakeChatModel(messages=replies)


@pytest.fixture(autouse=True)
def skip_retry_delays(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("langchain.agents.middleware.model_retry.asyncio.sleep", AsyncMock())


async def test_answer_survives_two_failed_model_calls() -> None:
    model = create_fake_model(ConnectionError(), ConnectionError(), "Because.")
    result = await build_single_graph(model).ainvoke(GRAPH_INPUT)
    assert result["messages"][-1].text == "Because."


async def test_lasting_failure_is_an_error_and_not_an_answer() -> None:
    model = create_fake_model(*[ConnectionError("Provider is down")] * 3, "Too late.")

    with pytest.raises(ConnectionError, match="Provider is down"):
        await build_single_graph(model).ainvoke(GRAPH_INPUT)
