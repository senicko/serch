from collections.abc import AsyncIterator
from typing import Any

from langchain_core.exceptions import IncompleteStreamError, ModelError
from langchain_core.language_models import BaseChatModel
from langchain_core.outputs import ChatGenerationChunk
from langchain_openrouter import ChatOpenRouter
from openrouter.errors import OpenRouterError
from pydantic import SecretStr

MAX_SILENCE_MS = 60_000
TEMPORARY_CLIENT_ERRORS = {408, 429}


class OpenRouterChatModel(ChatOpenRouter):
    """
    `ChatOpenRouter` that reports failures of a streamed answer as LangChain errors.

    Raises:
        IncompleteStreamError: The provider failed in the middle of the answer.
        ModelError: The request would be refused again, so LangChain does not retry it.
    """

    async def _astream(self, *args: Any, **kwargs: Any) -> AsyncIterator[ChatGenerationChunk]:  # noqa: ANN401
        try:
            async for chunk in super()._astream(*args, **kwargs):
                if chunk.message.response_metadata.get("finish_reason") == "error":
                    raise IncompleteStreamError("The provider failed in the middle of the answer")

                yield chunk
        except OpenRouterError as error:
            if 400 <= error.status_code < 500 and error.status_code not in TEMPORARY_CLIENT_ERRORS:
                raise ModelError(str(error)) from error

            raise


def create_chat_model(api_key: SecretStr, model: str, base_url: str | None = None) -> BaseChatModel:
    """Create a chat model that is called through OpenRouter, without retries or stored prompts."""

    return OpenRouterChatModel(
        model=model,
        api_key=api_key,
        base_url=base_url,
        timeout=MAX_SILENCE_MS,
        max_retries=0,
        model_kwargs={"retries": None},
        require_finish_signal=True,
        openrouter_provider={
            "data_collection": "deny",
            "require_parameters": True,
        },
        app_url=None,
        app_title=None,
    )
