import pytest


@pytest.fixture(autouse=True)
def skip_retry_delays(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "langchain.agents.middleware.model_retry.calculate_delay", lambda *_, **__: 0
    )
