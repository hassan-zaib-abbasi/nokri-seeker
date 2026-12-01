import io
from abc import ABC, abstractmethod
from typing import Any, ClassVar

import docx
import pymupdf

from app.core.registry import Registry
from app.modules.documents.toolkit.models import (
    DocumentFormatError,
    Line,
    ParsedDocument,
    ReaderOptions,
)
from app.modules.documents.toolkit.sections import detect_sections

HEADING_SIZE_RATIO = 1.15


class DocumentReader(ABC):
    extensions: ClassVar[tuple[str, ...]]

    @abstractmethod
    def read(self, data: bytes, options: ReaderOptions) -> ParsedDocument: ...


document_readers: Registry[type[DocumentReader]] = Registry("document reader")


def reader_for(extension: str) -> DocumentReader:
    for reader_cls in document_readers.items().values():
        if extension.lower() in reader_cls.extensions:
            return reader_cls()
    raise DocumentFormatError(f"No reader for .{extension}")


def _build(
    lines: list[Line],
    pages: int,
    tables: list[list[list[str]]],
    options: ReaderOptions,
    ocr_used: bool = False,
) -> ParsedDocument:
    return ParsedDocument(
        text="\n".join(line.text for line in lines).strip(),
        pages=pages,
        sections=detect_sections(lines, options.known_headings),
        tables=tables,
        ocr_used=ocr_used,
    )


@document_readers.register("pdf")
class PdfReader(DocumentReader):
    extensions = ("pdf",)

    def read(self, data: bytes, options: ReaderOptions) -> ParsedDocument:
        try:
            doc: Any = pymupdf.open(stream=data, filetype="pdf")  # type: ignore[no-untyped-call]
        except Exception as exc:
            raise DocumentFormatError("Not a readable PDF") from exc
        with doc:
            lines: list[Line] = []
            tables: list[list[list[str]]] = []
            for page in doc:
                lines.extend(self._page_lines(page))
                for table in page.find_tables().tables:
                    tables.append([[cell or "" for cell in row] for row in table.extract()])
            text_chars = sum(len(line.text) for line in lines)
            if options.ocr_enabled and text_chars < options.ocr_min_chars_per_page * max(
                len(doc), 1
            ):
                return _build(self._ocr_lines(doc, options), len(doc), tables, options, True)
            return _build(lines, len(doc), tables, options)

    @staticmethod
    def _page_lines(page: Any) -> list[Line]:
        blocks = page.get_text("dict")["blocks"]
        spans = [
            span
            for block in blocks
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip()
        ]
        if not spans:
            return []
        sizes = sorted(span["size"] for span in spans)
        body_size = sizes[len(sizes) // 2]
        result: list[Line] = []
        for block in blocks:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"]).strip()
                if not text:
                    continue
                largest = max(span["size"] for span in line["spans"])
                bold = all(span["flags"] & 16 for span in line["spans"] if span["text"].strip())
                result.append(Line(text, largest >= body_size * HEADING_SIZE_RATIO or bold))
        return result

    @staticmethod
    def _ocr_lines(doc: Any, options: ReaderOptions) -> list[Line]:
        try:
            import pytesseract
            from PIL import Image
        except ImportError as exc:
            raise DocumentFormatError("OCR is enabled but pytesseract/Pillow is missing") from exc
        pytesseract.pytesseract.tesseract_cmd = options.ocr_command
        lines: list[Line] = []
        for page in doc:
            pixmap = page.get_pixmap(dpi=options.ocr_dpi)
            image = Image.open(io.BytesIO(pixmap.tobytes("png")))
            text = pytesseract.image_to_string(image, lang=options.ocr_languages)
            lines.extend(Line(row) for row in text.splitlines())
        return lines


@document_readers.register("docx")
class DocxReader(DocumentReader):
    extensions = ("docx",)

    def read(self, data: bytes, options: ReaderOptions) -> ParsedDocument:
        try:
            document = docx.Document(io.BytesIO(data))
        except Exception as exc:
            raise DocumentFormatError("Not a readable DOCX") from exc
        lines = []
        for paragraph in document.paragraphs:
            style = (paragraph.style.name or "").lower() if paragraph.style else ""
            runs = [run for run in paragraph.runs if run.text.strip()]
            bold = bool(runs) and all(run.bold for run in runs)
            hint = style.startswith(("heading", "title")) or bold
            lines.append(Line(paragraph.text, hint))
        tables = [
            [[cell.text.strip() for cell in row.cells] for row in table.rows]
            for table in document.tables
        ]
        for table in tables:
            lines.extend(Line(" | ".join(row)) for row in table)
        return _build(lines, 1, tables, options)


@document_readers.register("text")
class TextReader(DocumentReader):
    extensions = ("txt",)

    def read(self, data: bytes, options: ReaderOptions) -> ParsedDocument:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DocumentFormatError("Text file must be UTF-8") from exc
        return _build([Line(row) for row in text.splitlines()], 1, [], options)


@document_readers.register("markdown")
class MarkdownReader(DocumentReader):
    extensions = ("md", "markdown")

    def read(self, data: bytes, options: ReaderOptions) -> ParsedDocument:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DocumentFormatError("Markdown file must be UTF-8") from exc
        lines = [
            Line(row.lstrip("#").strip(), True) if row.startswith("#") else Line(row)
            for row in text.splitlines()
        ]
        return _build(lines, 1, [], options)
