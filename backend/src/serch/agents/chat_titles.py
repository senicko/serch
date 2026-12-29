import asyncio
import logging
from dataclasses import dataclass
from uuid import UUID

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from serch.agents.prompts import CHAT_TITLE_PROMPT, CHAT_TITLE_REQUEST
from serch.application.projects.service import ProjectService

MODEL_TIME_LIMIT_SECONDS = 20
MAX_MODEL_CALLS = 2
MAX_TITLE_TOKENS = 40
MAX_TITLE_LENGTH = 80
MAX_READ_LENGTH = 2000
"""How many characters of a question the model reads."""

logger = logging.getLogger(__name__)


class UnusableTitleError(Exception):
    """The model wrote something that cannot be a title."""


@dataclass(frozen=True)
class ChatTitleWriter:
    """Gives new chats a short title that a small model writes."""

    project_service: ProjectService
    model: BaseChatModel

    async def write_title(self, chat_id: UUID) -> None:
        """
        Replace the provisional title of a chat, or make it final if the model fails.

        Does nothing if the chat was deleted or already has its final title.
        """

        question = await self.project_service.find_question_to_title(chat_id)
        if question is None:
            return

        title = None

        try:
            async with asyncio.timeout(MODEL_TIME_LIMIT_SECONDS):
                title = await self._generate_title(question)
        except Exception as error:
            logger.warning("Chat %s keeps its first title: %s", chat_id, type(error).__name__)

        await self.project_service.finish_title(chat_id, title)

    async def _generate_title(self, question: str) -> str:
        """
        Ask the model for a title.

        Raises:
            UnusableTitleError: The model did not write a title.
        """

        model = self.model.bind(max_tokens=MAX_TITLE_TOKENS).with_retry(
            stop_after_attempt=MAX_MODEL_CALLS,
            wait_exponential_jitter=False,
        )

        reply = await model.ainvoke(
            [
                SystemMessage(CHAT_TITLE_PROMPT),
                HumanMessage(CHAT_TITLE_REQUEST.format(question=question[:MAX_READ_LENGTH])),
            ]
        )

        return parse_title(reply.text)


def parse_title(reply: str) -> str:
    """
    Return the title in the reply of a model, without Markdown, quotation marks or a final period.

    Raises:
        UnusableTitleError: The reply is empty or too long for a title.
    """

    first_line = reply.replace("\0", "").strip().partition("\n")[0]
    title = " ".join(first_line.split()).lstrip("# ").removesuffix(".")
    title = title.strip("*`\"'“”„ ").removesuffix(".")

    if not title or len(title) > MAX_TITLE_LENGTH:
        raise UnusableTitleError

    return title
