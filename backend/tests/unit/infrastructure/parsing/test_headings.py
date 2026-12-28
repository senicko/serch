import pytest

from serch.infrastructure.parsing.headings import build_heading_paths, is_bibliography_heading


def test_numbers_tell_which_sections_contain_a_section() -> None:
    headings = [
        "Abstract",
        "2. Method",
        "2.1. Data",
        "2.1.3 Splits",
        "Limits",
        "A Proofs",
        "A.1 One",
    ]

    assert build_heading_paths(headings) == {
        "Abstract": ["Abstract"],
        "2. Method": ["2. Method"],
        "2.1. Data": ["2. Method", "2.1. Data"],
        "2.1.3 Splits": ["2. Method", "2.1. Data", "2.1.3 Splits"],
        "Limits": ["Limits"],
        "A Proofs": ["A Proofs"],
        "A.1 One": ["A Proofs", "A.1 One"],
    }


@pytest.mark.parametrize(
    ("heading", "is_bibliography"),
    [
        ("References", True),
        ("7. REFERENCES", True),
        ("Reference implementation", False),
    ],
)
def test_bibliography_is_recognized_by_its_heading(heading: str, is_bibliography: bool) -> None:
    assert is_bibliography_heading(heading) is is_bibliography
