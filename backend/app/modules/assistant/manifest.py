from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.entitlements import Entitlements, entitlements_for
from app.core.modules import ModuleManifest
from app.modules.ai.public import AIPort
from app.modules.applications.public import ApplicationsPort
from app.modules.assistant.mcp_router import mcp_router
from app.modules.assistant.repository import (
    KeysRepository,
    PrefsRepository,
    ThreadsRepository,
    ensure_indexes,
)
from app.modules.assistant.router import chat_router, keys_router
from app.modules.assistant.service import AssistantService
from app.modules.assistant.tools import Ports
from app.modules.audit.public import AuditPort
from app.modules.automation.public import AutomationPort
from app.modules.documents.public import DocumentsPort
from app.modules.email.public import EmailPort
from app.modules.jobs.public import JobsPort
from app.modules.users.public import UsersPort


def register(container: Container) -> None:
    def build(c: Container) -> AssistantService:
        db = c.resolve(MongoConnection).db

        async def entitlements(user_id: str) -> Entitlements:
            return await entitlements_for(c, user_id)

        return AssistantService(
            keys=KeysRepository(db),
            threads=ThreadsRepository(db),
            prefs=PrefsRepository(db),
            ports=Ports(
                applications=c.resolve(ApplicationsPort),  # type: ignore[type-abstract]
                jobs=c.resolve(JobsPort),  # type: ignore[type-abstract]
                documents=c.resolve(DocumentsPort),  # type: ignore[type-abstract]
                email=c.resolve(EmailPort),  # type: ignore[type-abstract]
                automation=c.resolve(AutomationPort),  # type: ignore[type-abstract]
                users=c.resolve(UsersPort),  # type: ignore[type-abstract]
                audit=c.resolve(AuditPort),  # type: ignore[type-abstract]
            ),
            ai=c.resolve(AIPort),  # type: ignore[type-abstract]
            users=c.resolve(UsersPort),  # type: ignore[type-abstract]
            entitlements=entitlements,
            settings=c.resolve(Settings),
        )

    container.register(AssistantService, build)


async def on_startup(container: Container) -> None:
    await container.resolve(AssistantService).reset_stuck()


manifest = ModuleManifest(
    name="assistant",
    depends_on=["audit", "ai", "applications", "automation", "documents", "email", "jobs", "users"],
    routers=[chat_router, keys_router, mcp_router],
    register=register,
    on_startup=on_startup,
    ensure_indexes=ensure_indexes,
)
