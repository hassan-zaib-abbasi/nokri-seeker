import html
import logging
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from app.core.registry import Registry
from app.modules.documents.toolkit.html_to_docx import html_to_docx
from app.modules.documents.toolkit.models import DocumentFormatError, ParsedDocument, ReaderOptions
from app.modules.documents.toolkit.pdf_engines import PdfEngine
from app.modules.documents.toolkit.readers import reader_for


@dataclass(frozen=True)
class ConverterDeps:
    libreoffice_path: str
    timeout_seconds: int
    pdf_engine: PdfEngine
    reader_options: ReaderOptions


class Converter(ABC):
    """Higher priority wins when several converters support the same pair."""

    priority: ClassVar[int]

    def __init__(self, deps: ConverterDeps) -> None:
        self.deps = deps

    @abstractmethod
    def supports(self, source: str, target: str) -> bool: ...

    @abstractmethod
    def convert(self, data: bytes, source: str, target: str) -> bytes: ...


converters: Registry[type[Converter]] = Registry("converter")


@converters.register("libreoffice")
class LibreOfficeConverter(Converter):
    priority = 100
    formats = frozenset({"pdf", "docx", "odt", "txt", "html"})

    def supports(self, source: str, target: str) -> bool:
        path = self.deps.libreoffice_path
        return bool(path) and Path(path).exists() and {source, target} <= self.formats

    def convert(self, data: bytes, source: str, target: str) -> bytes:
        with tempfile.TemporaryDirectory() as workdir:
            input_path = Path(workdir) / f"input.{source}"
            input_path.write_bytes(data)
            subprocess.run(
                [
                    self.deps.libreoffice_path,
                    "--headless",
                    "--convert-to",
                    target,
                    "--outdir",
                    workdir,
                    str(input_path),
                ],
                check=True,
                capture_output=True,
                timeout=self.deps.timeout_seconds,
            )
            output = Path(workdir) / f"input.{target}"
            if not output.exists():
                raise DocumentFormatError("LibreOffice did not produce an output file")
            return output.read_bytes()


@converters.register("pdf2docx")
class Pdf2DocxConverter(Converter):
    priority = 50

    def supports(self, source: str, target: str) -> bool:
        return (source, target) == ("pdf", "docx")

    def convert(self, data: bytes, source: str, target: str) -> bytes:
        from pdf2docx import Converter as Pdf2Docx

        with tempfile.TemporaryDirectory() as workdir:
            pdf_path, docx_path = Path(workdir) / "in.pdf", Path(workdir) / "out.docx"
            pdf_path.write_bytes(data)
            root_logger = logging.getLogger()
            previous_level = root_logger.level
            root_logger.setLevel(
                logging.WARNING
            )  # pdf2docx logs every step at INFO on the root logger
            converter = Pdf2Docx(str(pdf_path))
            try:
                converter.convert(str(docx_path))
            finally:
                converter.close()
                root_logger.setLevel(previous_level)
            return docx_path.read_bytes()


def parsed_to_html(parsed: ParsedDocument) -> str:
    parts = ["<html><body>"]
    for section in parsed.sections:
        if section.heading:
            parts.append(f"<h2>{html.escape(section.heading)}</h2>")
        parts.extend(f"<p>{html.escape(line)}</p>" for line in section.content.splitlines())
    parts.append("</body></html>")
    return "".join(parts)


@converters.register("via_text")
class ViaTextConverter(Converter):
    """Lossy fallback: extract structure, then re-render. Always available."""

    priority = 10
    targets = frozenset({"pdf", "docx", "html", "txt"})

    def supports(self, source: str, target: str) -> bool:
        try:
            reader_for(source)
        except DocumentFormatError:
            return False
        return target in self.targets and source != target

    def convert(self, data: bytes, source: str, target: str) -> bytes:
        parsed = reader_for(source).read(data, self.deps.reader_options)
        if target == "txt":
            return parsed.text.encode("utf-8")
        markup = parsed_to_html(parsed)
        if target == "html":
            return markup.encode("utf-8")
        if target == "docx":
            return html_to_docx(markup)
        return self.deps.pdf_engine.html_to_pdf(markup)
