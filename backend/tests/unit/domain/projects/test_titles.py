import pytest

from serch.domain.projects.titles import build_provisional_title


@pytest.mark.parametrize(
    ("question", "title"),
    [
        ("Why do\n  they differ?", "Why do they differ?"),
        ("x" * 60, "x" * 60),
        ("x" * 61, "x" * 60 + "…"),
        (f"{'x' * 50} and many more words", f"{'x' * 50} and many…"),
    ],
    ids=["line break", "longest", "one long word", "cut between words"],
)
def test_beginning_of_the_question_is_the_first_title(question: str, title: str) -> None:
    assert build_provisional_title(question) == title
