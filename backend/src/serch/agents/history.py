from langchain_core.messages import AIMessage, AnyMessage, HumanMessage

from serch.domain.projects.models import Message

UNANSWERED = "This question has no answer, because the user cancelled it or answering it failed."


def build_history(messages: list[Message]) -> list[AnyMessage]:
    """
    Convert the messages of a chat, which end with a new question, for the model.

    An earlier question without an answer is marked as such. The model would otherwise answer it
    together with the new one.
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
