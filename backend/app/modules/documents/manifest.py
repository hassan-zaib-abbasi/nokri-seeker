from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.events import EventBus
from app.core.modules import ModuleManifest
from app.core.storage import FileStorage
from app.modules.documents.admin_router import admin_router
from app.modules.documents.permissions import PERMISSIONS
from app.modules.documents.public import DocumentsPort, TemplatesPort
from app.modules.documents.repository import (
    DocumentsRepository,
    TemplatesRepository,
    ensure_indexes,
)
from app.modules.documents.router import router
from app.modules.documents.service import DocumentsService
from app.modules.documents.templates_service import TemplatesService
from app.modules.documents.toolkit.models import ReaderOptions
from app.modules.documents.toolkit.pdf_engines import pdf_engines
from app.modules.documents.toolkit.service import DocumentToolkit
from app.modules.documents.validation import UploadRules


def _toolkit(c: Container) -> DocumentToolkit:
    s = c.resolve(Settings)
    return DocumentToolkit(
        reader_options=ReaderOptions(
            known_headings=frozenset(h.lower() for h in s.CV_SECTION_HEADINGS),
            ocr_enabled=s.OCR_ENABLED,
            ocr_command=s.OCR_TESSERACT_CMD,
            ocr_languages=s.OCR_LANGUAGES,
            ocr_min_chars_per_page=s.OCR_MIN_TEXT_CHARS_PER_PAGE,
            ocr_dpi=s.OCR_RENDER_DPI,
        ),
        pdf_engine=pdf_engines.get(s.PDF_RENDER_ENGINE)(),
        libreoffice_path=s.LIBREOFFICE_PATH,
        conversion_timeout_seconds=s.CONVERSION_TIMEOUT_SECONDS,
    )


def _documents(c: Container) -> DocumentsService:
    s = c.resolve(Settings)
    return DocumentsService(
        repository=DocumentsRepository(c.resolve(MongoConnection).db),
        storage=c.resolve(FileStorage),  # type: ignore[type-abstract]
        toolkit=c.resolve(DocumentToolkit),
        events=c.resolve(EventBus),
        rules=UploadRules(
            allowed_extensions=frozenset(e.lower() for e in s.UPLOAD_ALLOWED_EXTENSIONS),
            max_bytes=int(s.UPLOAD_MAX_SIZE_MB * 1024 * 1024),
            max_name_length=s.UPLOAD_FILENAME_MAX_LENGTH,
        ),
        max_text_chars=s.DOCUMENT_TEXT_MAX_CHARS,
    )


def _templates(c: Container) -> TemplatesService:
    return TemplatesService(
        repository=TemplatesRepository(c.resolve(MongoConnection).db),
        storage=c.resolve(FileStorage),  # type: ignore[type-abstract]
        toolkit=c.resolve(DocumentToolkit),
        templates_dir=c.resolve(Settings).TEMPLATES_DIR,
    )


def register(container: Container) -> None:
    container.register(DocumentToolkit, _toolkit)
    container.register(DocumentsService, _documents)
    container.register(DocumentsPort, lambda c: c.resolve(DocumentsService))  # type: ignore[type-abstract]
    container.register(TemplatesService, _templates)
    container.register(TemplatesPort, lambda c: c.resolve(TemplatesService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(TemplatesService).seed()


manifest = ModuleManifest(
    name="documents",
    routers=[router],
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    on_startup=on_startup,
    ensure_indexes=ensure_indexes,
)
