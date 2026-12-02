import app.modules.email.transport  # noqa: F401  (registers transports)
from app.core.config import Settings
from app.core.container import Container
from app.core.crypto import SecretBox
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.ai.public import AIPort
from app.modules.applications.public import ApplicationsPort
from app.modules.audit.public import AuditPort
from app.modules.candidate.public import CandidatePort
from app.modules.documents.public import DocumentsPort
from app.modules.email.public import EmailPort
from app.modules.email.router import router
from app.modules.email.service import EmailService
from app.modules.email.transport.base import email_senders, mailbox_readers
from app.modules.system_settings.public import SystemSettingsPort


def register(container: Container) -> None:
    def build(c: Container) -> EmailService:
        settings = c.resolve(Settings)
        return EmailService(
            db=c.resolve(MongoConnection).db,
            settings=settings,
            secrets=c.resolve(SecretBox),
            sender=email_senders.get(settings.EMAIL_SENDER).from_settings(settings),
            reader=mailbox_readers.get(settings.EMAIL_READER).from_settings(settings),
            applications=c.resolve(ApplicationsPort),  # type: ignore[type-abstract]
            documents=c.resolve(DocumentsPort),  # type: ignore[type-abstract]
            candidate=c.resolve(CandidatePort),  # type: ignore[type-abstract]
            ai=c.resolve(AIPort),  # type: ignore[type-abstract]
            system=c.resolve(SystemSettingsPort),  # type: ignore[type-abstract]
            audit=c.resolve(AuditPort),  # type: ignore[type-abstract]
        )

    container.register(EmailService, build)
    container.register(EmailPort, lambda c: c.resolve(EmailService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(EmailService).ensure_indexes()


manifest = ModuleManifest(
    name="email",
    depends_on=["audit", "applications", "documents", "candidate", "cv", "ai", "system_settings"],
    routers=[router],
    register=register,
    on_startup=on_startup,
)
