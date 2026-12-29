import pytest

from serch.agents.citations import CitationFinder

DOCUMENT = "0197b5a0-0000-7000-8000-0000a1b2c3d4"


@pytest.mark.parametrize(
    ("text", "positions"),
    [
        ("One [a1b2c3d4-3], two [a1b2c3d4-12] and again [a1b2c3d4-3].", [3, 12]),
        ("Together [a1b2c3d4-12, a1b2c3d4-3] or [a1b2c3d4-4; a1b2c3d4-3].", [12, 3, 4]),
        ("Side by side [a1b2c3d4-3][a1b2c3d4-4]", [3, 4]),
        ("Never read [a1b2c3d4-5], of another document [ffffffff-3].", []),
        ("Not in brackets a1b2c3d4-3, and a longer number [a1b2c3d4-33].", []),
    ],
)
def test_only_chunks_that_were_read_are_citations(text: str, positions: list[int]) -> None:
    finder = CitationFinder()
    finder.add_read_chunks(f"{DOCUMENT}-{position}" for position in (3, 4, 12))

    assert finder.find_citations(text) == [f"{DOCUMENT}-{position}" for position in positions]
