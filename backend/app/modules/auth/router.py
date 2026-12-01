from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.auth import PrincipalPendingPasswordChange
from app.core.config import Settings
from app.core.container import provide
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.rate_limit import rate_limit
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.modules.auth.service import AuthService, ClientInfo, Session

router = APIRouter(prefix="/auth", tags=["auth"])

AuthDep = Annotated[AuthService, Depends(provide(AuthService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


def _registration_enabled(settings: SettingsDep) -> None:
    if not settings.ALLOW_SELF_REGISTRATION:
        raise PermissionDeniedError("Self-registration is disabled", code="registration_disabled")


def _client(request: Request) -> ClientInfo:
    return ClientInfo(
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _respond(response: Response, session: Session, settings: Settings) -> TokenResponse:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=session.refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )
    return TokenResponse(
        access_token=session.access_token,
        expires_in=session.expires_in,
        must_change_password=session.must_change_password,
    )


def _clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AUTH_LOGIN"))],
)
async def login(
    body: LoginRequest, request: Request, response: Response, auth: AuthDep, settings: SettingsDep
) -> TokenResponse:
    session = await auth.login(body.email, body.password, _client(request))
    return _respond(response, session, settings)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AUTH_REFRESH"))],
)
async def refresh(
    request: Request, response: Response, auth: AuthDep, settings: SettingsDep
) -> TokenResponse:
    token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not token:
        raise AuthenticationError("Session expired, please sign in again", code="no_refresh_token")
    session = await auth.refresh(token, _client(request))
    return _respond(response, session, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, auth: AuthDep, settings: SettingsDep) -> Response:
    await auth.logout(request.cookies.get(settings.REFRESH_COOKIE_NAME))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_cookie(response, settings)
    return response


@router.post(
    "/change-password",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AUTH_CHANGE_PASSWORD"))],
)
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    response: Response,
    principal: PrincipalPendingPasswordChange,
    auth: AuthDep,
    settings: SettingsDep,
) -> TokenResponse:
    session = await auth.change_password(
        principal.user_id, body.current_password, body.new_password, _client(request)
    )
    return _respond(response, session, settings)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_registration_enabled), Depends(rate_limit("RATE_LIMIT_AUTH_LOGIN"))],
)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    auth: AuthDep,
    settings: SettingsDep,
) -> TokenResponse:
    session = await auth.register(body.email, body.full_name, body.password, _client(request))
    return _respond(response, session, settings)
