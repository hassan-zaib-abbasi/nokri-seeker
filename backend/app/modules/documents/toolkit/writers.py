import io
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from docxtpl import DocxTemplate

from app.core.registry import Registry
from app.core.templating import TemplateRenderError, render_html
from app.modules.documents.toolkit.html_to_docx import html_to_docx
from app.modules.documents.toolkit.models import DocumentFormatError, TemplateSource
from app.modules.documents.toolkit.pdf_engines import PdfEngine


@dataclass(frozen=True)
class WriterDeps:
    pdf_engine: PdfEngine
    convert: Callable[[bytes, str, str], bytes]


class DocumentWriter(ABC):
    format: ClassVar[str]

    def __init__(self, deps: WriterDeps) -> None:
        self.deps = deps

    @abstractmethod
    def render(self, template: TemplateSource, context: dict[str, Any]) -> bytes: ...


document_writers: Registry[type[DocumentWriter]] = Registry("document writer")


def writer_for(fmt: str, deps: WriterDeps) -> DocumentWriter:
    for writer_cls in document_writers.items().values():
        if writer_cls.format == fmt:
            return writer_cls(deps)
    raise DocumentFormatError(f"No writer for format '{fmt}'")


def _render_docx_template(template: TemplateSource, context: dict[str, Any]) -> bytes:
    if template.docx_bytes is None:
        raise DocumentFormatError("DOCX template file is missing")
    document = DocxTemplate(io.BytesIO(template.docx_bytes))
    document.render(context, autoescape=True)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def _html_body(template: TemplateSource, context: dict[str, Any]) -> str:
    if template.engine != "html" or template.body is None:
        raise DocumentFormatError(f"Template engine '{template.engine}' cannot produce HTML")
    try:
        return render_html(template.body, context)
    except TemplateRenderError as exc:
        raise DocumentFormatError(str(exc)) from exc


@document_writers.register("html")
class HtmlWriter(DocumentWriter):
    format = "html"

    def render(self, template: TemplateSource, context: dict[str, Any]) -> bytes:
        return _html_body(template, context).encode("utf-8")


@document_writers.register("docx")
class DocxWriter(DocumentWriter):
    format = "docx"

    def render(self, template: TemplateSource, context: dict[str, Any]) -> bytes:
        if template.engine == "docx":
            return _render_docx_template(template, context)
        return html_to_docx(_html_body(template, context))


@document_writers.register("pdf")
class PdfWriter(DocumentWriter):
    format = "pdf"

    def render(self, template: TemplateSource, context: dict[str, Any]) -> bytes:
        if template.engine == "docx":
            return self.deps.convert(_render_docx_template(template, context), "docx", "pdf")
        return self.deps.pdf_engine.html_to_pdf(_html_body(template, context))
