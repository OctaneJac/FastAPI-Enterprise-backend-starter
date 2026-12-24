"""Builds services for the routes."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import SessionDep
from app.modules.identity.application.authentication_service import AuthenticationService
from app.modules.identity.application.session_service import SessionService
from app.modules.identity.domain.current_user import CurrentUser
from app.modules.identity.domain.exceptions import (
    IdentityProviderError,
    InvalidSessionError,
)
from app.modules.identity.infrastructure.workos_client import async_client, jwks_client


def get_authentication_service(session: SessionDep) -> AuthenticationService:
    return AuthenticationService(async_client, session)


AuthenticationServiceDep = Annotated[
    AuthenticationService, Depends(get_authentication_service)
]


def get_session_service() -> SessionService:
    return SessionService(async_client, jwks_client)


SessionServiceDep = Annotated[SessionService, Depends(get_session_service)]

bearer = HTTPBearer(auto_error=False)


def unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, message, headers={"WWW-Authenticate": "Bearer"}
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    service: SessionServiceDep,
) -> CurrentUser:
    """Add this to any route that requires a logged-in user."""
    if credentials is None:
        raise unauthorized("Not authenticated")
    try:
        return await service.authenticate(credentials.credentials)
    except InvalidSessionError as error:
        raise unauthorized(str(error)) from error
    except IdentityProviderError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
