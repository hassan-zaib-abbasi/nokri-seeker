import io
from abc import ABC, abstractmethod

from app.core.registry import Registry
from app.modules.documents.toolkit.models import DocumentFormatError


class PdfEngine(ABC):
    @abstractmethod
    def html_to_pdf(self, html: str) -> bytes: ...


pdf_engines: Registry[type[PdfEngine]] = Registry("pdf engine")


@pdf_engines.register("xhtml2pdf")
class Xhtml2PdfEngine(PdfEngine):
    def html_to_pdf(self, html: str) -> bytes:
        from xhtml2pdf import pisa

        output = io.BytesIO()
        result = pisa.CreatePDF(src=html, dest=output, encoding="utf-8")
        if result.err:
            raise DocumentFormatError("Failed to render PDF from HTML")
        return output.getvalue()


@pdf_engines.register("weasyprint")
class WeasyPrintEngine(PdfEngine):
    def html_to_pdf(self, html: str) -> bytes:
        try:
            from weasyprint import HTML
        except (ImportError, OSError) as exc:
            raise DocumentFormatError(
                "WeasyPrint is not available. Install it (and GTK on Windows) or use xhtml2pdf."
            ) from exc
        return bytes(HTML(string=html).write_pdf())
