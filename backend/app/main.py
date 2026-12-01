from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import bootstrap
from app.core.auth import ADMIN_AREA_PERMISSION, require_permissions
from app.core.config import Settings, get_settings
from app.core.db import MongoConnection
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.request_context import REQUEST_ID_HEADER, RequestContextMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT, settings.LOG_REDACT_KEYS)
    container, manifests = bootstrap.build(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await bootstrap.start(container, manifests)
        yield
        await bootstrap.stop(container, manifests)

    app = FastAPI(
        title=settings.APP_NAME,
        lifespan=lifespan,
        docs_url=None if settings.is_production else f"{settings.API_PREFIX}/docs",
        openapi_url=None if settings.is_production else f"{settings.API_PREFIX}/openapi.json",
        redoc_url=None,
    )
    app.state.container = container
    app.state.manifests = manifests

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )
    register_error_handlers(app)

    api = APIRouter(prefix=settings.API_PREFIX)
    admin = APIRouter(
        prefix="/admin", dependencies=[Depends(require_permissions(ADMIN_AREA_PERMISSION))]
    )
    for manifest in manifests:
        for router in manifest.routers:
            api.include_router(router)
        for router in manifest.admin_routers:
            admin.include_router(router)
    api.include_router(admin)

    @api.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        await container.resolve(MongoConnection).ping()
        return {"status": "ok"}

    app.include_router(api)
    return app
