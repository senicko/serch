from uuid import UUID

from serch.agents.history import UNANSWERED, build_history
from serch.domain.projects.models import Message


def test_only_the_new_question_is_left_for_the_model_to_answer() -> None:
    messages = [
        Message(UUID(int=1), "user", "Answered", []),
        Message(UUID(int=2), "assistant", "Answer", []),
        Message(UUID(int=3), "user", "Cancelled", []),
        Message(UUID(int=4), "user", "New", []),
    ]

    assert [(message.type, message.content) for message in build_history(messages)] == [
        ("human", "Answered"),
        ("ai", "Answer"),
        ("human", "Cancelled"),
        ("ai", UNANSWERED),
        ("human", "New"),
    ]
