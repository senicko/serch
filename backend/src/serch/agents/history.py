from langchain_core.messages import AIMessage, AnyMessage, HumanMessage

from serch.domain.projects.models import Message

UNANSWERED = "This question has no answer, because the user cancelled it or answering it failed."


def build_history(messages: list[Message]) -> list[AnyMessage]:
    """
    Convert the messages of a chat for the model and mark earlier questions without an answer.

    Args:
        messages: The messages of the chat, which end with the new question.
    """

    history: list[AnyMessage] = []

    for message in messages:
        if message.role == "assistant":
            history.append(AIMessage(message.content))
            continue

        if history and history[-1].type == "human":
            history.append(AIMessage(UNANSWERED))

        history.append(HumanMessage(message.content))

    return history
