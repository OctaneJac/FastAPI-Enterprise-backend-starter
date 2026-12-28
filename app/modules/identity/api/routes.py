from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status

from app.modules.identity.api.dependencies import CurrentUserDep
from app.modules.identity.application.session_service import SessionService
from app.modules.identity.domain.exceptions import (
    IdentityProviderError,
    InvalidSessionError,
)
from app.modules.identity.infrastructure.workos_client import async_client
from app.shared.responses import ResponseService

router = APIRouter(prefix="/auth", tags=["auth"])
session_service = SessionService(async_client)

COOKIE_NAME = "refresh_token"
# The path means the browser only sends this cookie to the auth routes.
COOKIE_OPTIONS = {"path": "/api/auth", "httponly": True, "secure": True, "samesite": "lax"}

def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=60 * 60 * 24 * 30, **COOKIE_OPTIONS)

@router.post("/refresh")
async def refresh(refresh_token: Annotated[str | None, Cookie()] = None):
    if refresh_token is None:
        return ResponseService.unauthorized()
    try:
        session = await session_service.refresh(refresh_token)
    except InvalidSessionError as error:
        response = ResponseService.unauthorized(str(error))
        response.delete_cookie(COOKIE_NAME, **COOKIE_OPTIONS)
        return response
    except IdentityProviderError as error:
        return ResponseService.error(str(error), status.HTTP_503_SERVICE_UNAVAILABLE)

    response = ResponseService.success(data={"access_token": session.access_token})
    set_refresh_cookie(response, session.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return response

@router.post("/logout")
async def logout(current_user: CurrentUserDep):
    try:
        await session_service.logout(current_user.session_id)
    except IdentityProviderError as error:
        # Keep the cookie so the user can try again.
        return ResponseService.error(str(error), status.HTTP_503_SERVICE_UNAVAILABLE)

    response = ResponseService.no_content()
    response.delete_cookie(COOKIE_NAME, **COOKIE_OPTIONS)
    return response
        
