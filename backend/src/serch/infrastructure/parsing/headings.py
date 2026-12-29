import re
from collections.abc import Iterable

NUMBERED_HEADING = re.compile(r"(?P<number>(?:[A-Z]|\d+)(?:\.\d+)*)\.?\s+(?P<title>\S.*)")

BIBLIOGRAPHY_TITLES = {"references", "references and notes", "bibliography", "literature cited"}


def build_heading_paths(headings: Iterable[str]) -> dict[str, list[str]]:
    """
    Find the sections around each section by its number, such as 2 and 2.1 around 2.1.3.

    Args:
        headings: The headings of a document in reading order.

    Returns:
        For each heading, the headings of the sections around it, followed by itself. A heading
        without a number stands alone.
    """

    headings_by_number: dict[str, str] = {}
    paths: dict[str, list[str]] = {}

    for heading in headings:
        match = NUMBERED_HEADING.fullmatch(heading)
        path = [heading]

        if match:
            parts = match["number"].split(".")
            outer_numbers = [".".join(parts[:length]) for length in range(1, len(parts))]
            path = [
                *(
                    headings_by_number[number]
                    for number in outer_numbers
                    if number in headings_by_number
                ),
                heading,
            ]
            headings_by_number[match["number"]] = heading

        paths[heading] = path

    return paths


def is_bibliography_heading(heading: str) -> bool:
    """Return whether a section with this heading lists the cited works."""

    match = NUMBERED_HEADING.fullmatch(heading)
    title = match["title"] if match else heading

    return title.strip(" .:").casefold() in BIBLIOGRAPHY_TITLES
