from collections.abc import Sequence
from typing import NamedTuple

PAGE_WIDTH = 600
PAGE_HEIGHT = 800


class Line(NamedTuple):
    text: str
    left: float
    baseline: float
    """Distance from the bottom of the page in points."""
    size: float
    font: str = "Regular"


def create_pdf(pages: Sequence[Sequence[Line]]) -> bytes:
    """Create a PDF with lines of text, using fonts that every reader has."""

    page_numbers = [5 + 2 * index for index in range(len(pages))]
    kids = " ".join(f"{number} 0 R" for number in page_numbers)

    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
    ]

    for number, lines in zip(page_numbers, pages, strict=True):
        content = "\n".join(
            f"BT /{line.font} {line.size} Tf {line.left} {line.baseline} Td ({line.text}) Tj ET"
            for line in lines
        )

        objects += [
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
            f"/Contents {number + 1} 0 R "
            "/Resources << /Font << /Regular 3 0 R /Bold 4 0 R >> >> >>",
            f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        ]

    pdf = "%PDF-1.4\n"
    offsets = []

    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n"

    entries = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    size = len(objects) + 1

    return (
        f"{pdf}xref\n0 {size}\n0000000000 65535 f \n{entries}"
        f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(pdf)}\n%%EOF"
    ).encode("latin-1")
