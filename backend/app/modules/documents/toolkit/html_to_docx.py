import io
from html.parser import HTMLParser

import docx
from docx.document import Document as DocxDocument
from docx.text.paragraph import Paragraph

HEADING_LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4}
BLOCK_TAGS = {"p", "div", "li", "td", "th", *HEADING_LEVELS}
SKIPPED_TAGS = {"style", "script", "head", "title"}


class _HtmlToDocx(HTMLParser):
    """Maps a CV-friendly HTML subset (headings, paragraphs, lists, bold, italic) to DOCX."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.document: DocxDocument = docx.Document()
        self._paragraph: Paragraph | None = None
        self._bold = 0
        self._italic = 0
        self._skip = 0
        self._list_style: list[str] = []

    def _start_paragraph(self, tag: str) -> None:
        if tag in HEADING_LEVELS:
            self._paragraph = self.document.add_heading(level=HEADING_LEVELS[tag])
        elif tag == "li":
            style = self._list_style[-1] if self._list_style else "List Bullet"
            self._paragraph = self.document.add_paragraph(style=style)
        else:
            self._paragraph = self.document.add_paragraph()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIPPED_TAGS:
            self._skip += 1
        elif tag in ("ul", "ol"):
            self._list_style.append("List Number" if tag == "ol" else "List Bullet")
        elif tag in BLOCK_TAGS:
            self._start_paragraph(tag)
        elif tag in ("b", "strong"):
            self._bold += 1
        elif tag in ("i", "em"):
            self._italic += 1
        elif tag == "br" and self._paragraph is not None:
            self._paragraph.add_run().add_break()

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIPPED_TAGS:
            self._skip -= 1
        elif tag in ("ul", "ol") and self._list_style:
            self._list_style.pop()
        elif tag in BLOCK_TAGS:
            self._paragraph = None
        elif tag in ("b", "strong"):
            self._bold -= 1
        elif tag in ("i", "em"):
            self._italic -= 1

    def handle_data(self, data: str) -> None:
        if self._skip or not data.strip():
            return
        if self._paragraph is None:
            self._paragraph = self.document.add_paragraph()
        run = self._paragraph.add_run(" ".join(data.split()) + (" " if data.endswith(" ") else ""))
        run.bold = self._bold > 0
        run.italic = self._italic > 0


def html_to_docx(html: str) -> bytes:
    parser = _HtmlToDocx()
    parser.feed(html)
    parser.close()
    output = io.BytesIO()
    parser.document.save(output)
    return output.getvalue()
