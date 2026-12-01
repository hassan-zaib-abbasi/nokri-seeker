from typing import Any

import anyio

from app.modules.documents.toolkit.converters import ConverterDeps, converters
from app.modules.documents.toolkit.models import (
    DocumentFormatError,
    ParsedDocument,
    ReaderOptions,
    TemplateSource,
)
from app.modules.documents.toolkit.pdf_engines import PdfEngine
from app.modules.documents.toolkit.readers import reader_for
from app.modules.documents.toolkit.writers import WriterDeps, writer_for


class DocumentToolkit:
    """Single entry point for reading, writing and converting. CPU-bound work runs in threads."""

    def __init__(
        self,
        reader_options: ReaderOptions,
        pdf_engine: PdfEngine,
        libreoffice_path: str,
        conversion_timeout_seconds: int,
    ) -> None:
        self._reader_options = reader_options
        self._converter_deps = ConverterDeps(
            libreoffice_path, conversion_timeout_seconds, pdf_engine, reader_options
        )
        self._writer_deps = WriterDeps(pdf_engine=pdf_engine, convert=self._convert_sync)

    def _convert_sync(self, data: bytes, source: str, target: str) -> bytes:
        candidates = [cls(self._converter_deps) for cls in converters.items().values()]
        supported = [c for c in candidates if c.supports(source, target)]
        if not supported:
            raise DocumentFormatError(f"Cannot convert .{source} to .{target}")
        best = max(supported, key=lambda c: c.priority)
        return best.convert(data, source, target)

    def conversion_targets(self, source: str, targets: list[str]) -> list[str]:
        candidates = [cls(self._converter_deps) for cls in converters.items().values()]
        return [t for t in targets if any(c.supports(source, t) for c in candidates)]

    async def read(self, data: bytes, extension: str) -> ParsedDocument:
        reader = reader_for(extension)
        return await anyio.to_thread.run_sync(reader.read, data, self._reader_options)

    async def render(self, template: TemplateSource, fmt: str, context: dict[str, Any]) -> bytes:
        writer = writer_for(fmt, self._writer_deps)
        return await anyio.to_thread.run_sync(writer.render, template, context)

    async def convert(self, data: bytes, source: str, target: str) -> bytes:
        return await anyio.to_thread.run_sync(self._convert_sync, data, source, target)
