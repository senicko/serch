import os
import signal
from collections.abc import AsyncIterator
from datetime import timedelta

import pytest

from serch.domain.ingestion.errors import ParsingTimedOutError, UnreadableDocumentError
from serch.infrastructure.parsing import docling
from serch.infrastructure.parsing.docling import (
    DoclingDocumentParser,
    ParserProcessError,
    open_docling_document_parser,
)
from tests.integration.support.pdf import Line, create_pdf

METHOD = [
    "We train one small model on a large set of images and compare it",
    "with a second model that has never seen any of these images before.",
]
DATA = [
    "The data set contains ten thousand photos of birds that volunteers",
    "collected in northern forests during the summer of the last year.",
]
CITED = "Lovelace, A. Notes on the analytical engine. Scientific Memoirs, 1843."
HIDDEN = "latexit sha1 base64 " * 20


def write_section(heading: str, lines: list[str], top: float) -> list[Line]:
    return [
        Line(heading, 60, top, 15, "Bold"),
        *(Line(text, 60, top - 26 - 14 * row, 11) for row, text in enumerate(lines)),
    ]


PAPER = create_pdf(
    [
        [
            Line("A Study of Birds", 220, 740, 20, "Bold"),
            *write_section("2. Method", METHOD, 660),
            Line(HIDDEN, 60, 400, 0.5),
        ],
        [
            *write_section("2.1. Data", DATA, 740),
            *write_section("References", [CITED], 600),
        ],
    ]
)


@pytest.fixture
async def document_parser() -> AsyncIterator[DoclingDocumentParser]:
    async with open_docling_document_parser() as document_parser:
        yield document_parser


async def test_chunks_have_their_text_section_and_place(
    document_parser: DoclingDocumentParser,
) -> None:
    chunks = (await document_parser.parse(PAPER)).chunks
    [method] = [chunk for chunk in chunks if "small model" in chunk.text]
    [data] = [chunk for chunk in chunks if "photos of birds" in chunk.text]
    [cited] = [chunk for chunk in chunks if "Lovelace" in chunk.text]

    assert [chunk.position for chunk in chunks] == list(range(len(chunks)))
    assert "latexit" not in "".join(chunk.text for chunk in chunks)
    assert data.text == " ".join(DATA)
    assert data.headings == ["2. Method", "2.1. Data"]
    assert (method.is_bibliography, data.is_bibliography, cited.is_bibliography) == (
        False,
        False,
        True,
    )

    [region] = data.regions
    assert region.page_number == 2
    assert region.left == pytest.approx(0.1, abs=0.01)
    assert region.top == pytest.approx(0.097, abs=0.02)
    assert region.bottom == pytest.approx(0.128, abs=0.02)
    assert 0.6 < region.right < 0.9


async def test_parser_survives_bad_files_and_the_end_of_its_process(
    document_parser: DoclingDocumentParser, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(UnreadableDocumentError):
        await document_parser.parse(PAPER[:600])

    with monkeypatch.context() as patch, pytest.raises(ParsingTimedOutError):
        patch.setattr(docling, "PARSING_TIME_LIMIT", timedelta(milliseconds=1))
        await document_parser.parse(PAPER)

    await document_parser.start()
    assert document_parser._process is not None
    assert document_parser._process.pid is not None
    os.kill(document_parser._process.pid, signal.SIGKILL)

    with pytest.raises(ParserProcessError):
        await document_parser.parse(PAPER)

    assert (await document_parser.parse(PAPER)).chunks
