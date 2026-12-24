from collections.abc import AsyncIterator
from typing import Any

from langchain_core.exceptions import IncompleteStreamError
from langchain_core.language_models import BaseChatModel
from langchain_core.outputs import ChatGenerationChunk
from langchain_openrouter import ChatOpenRouter
from pydantic import SecretStr

MAX_SILENCE_MS = 60_000


class OpenRouterChatModel(ChatOpenRouter):
    """`ChatOpenRouter` that raises if the provider fails in the middle of an answer."""

    async def _astream(self, *args: Any, **kwargs: Any) -> AsyncIterator[ChatGenerationChunk]:  # noqa: ANN401
        async for chunk in super()._astream(*args, **kwargs):
            if chunk.message.response_metadata.get("finish_reason") == "error":
                raise IncompleteStreamError("The provider failed in the middle of the answer")

            yield chunk


def create_chat_model(api_key: SecretStr, model: str, base_url: str | None = None) -> BaseChatModel:
    """
    Create a chat model that is called through OpenRouter.

    Only providers that do not store prompts are used. A call fails if nothing arrives for a
    minute, or if the answer stops before its end. The model never retries, so the caller decides.
    """

    return OpenRouterChatModel(
        model=model,
        api_key=api_key,
        base_url=base_url,
        timeout=MAX_SILENCE_MS,
        max_retries=0,
        model_kwargs={"retries": None},
        require_finish_signal=True,
        openrouter_provider={"data_collection": "deny", "require_parameters": True},
        app_url=None,
        app_title=None,
    )
