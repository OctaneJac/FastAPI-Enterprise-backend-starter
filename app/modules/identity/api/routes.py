from typing import Annotated

from fastapi import APIRouter, Cookie, Response, Request, status

from app.modules.identity.api.dependencies import CurrentUserDep
from app.modules.identity.application.authentication_service import AuthenticationService
from app.modules.identity.application.session_service import SessionService
from app.modules.identity.domain.exceptions import InvalidSessionError
from app.modules.identity.infrastructure.workos_client import async_client
from app.shared.responses import ResponseService
from app.modules.identity.api.schemas import LoginRequest, SignupRequest, VerifyEmailRequest, ForgotPasswordRequest
from workos.user_management import AuthenticateResponse
from app.core.database import SessionDep

router = APIRouter(prefix="/auth", tags=["auth"])
session_service = SessionService(async_client)
authentication_service = AuthenticationService(async_client)

COOKIE_NAME = "refresh_token"
# The path means the browser only sends this cookie to the auth routes.
COOKIE_OPTIONS = {"path": "/api/auth", "httponly": True, "secure": True, "samesite": "lax"}

def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=60 * 60 * 24 * 30, **COOKIE_OPTIONS)

def session_response(session: AuthenticateResponse) -> Response:
    """Access token in the body, refresh token in the cookie"""
    response = ResponseService.success(data={"access_token": session.access_token})
    set_refresh_cookie(response, session.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return response

@router.post("/login")
async def login(body: LoginRequest, request: Request):
    session = await authentication_service.login(
        email=body.email,
        password=body.password.get_secret_value(),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return session_response(session)

@router.post("/verify-email")
async def verify_email(body: VerifyEmailRequest, request: Request):
    session = await authentication_service.verify_email(
        code=body.code.strip(),
        pending_authentication_token=body.pending_authentication_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return session_response(session)

@router.post("/forgot-password")
async def forgot_password(body: ForgotPasswordRequest):
    await authentication_service.forgot_password(body.email)
    # The same answer whether or not the account exists.
    return ResponseService.success(message="If that account exists, we've sent a link")

@router.post("/refresh")
async def refresh(refresh_token: Annotated[str | None, Cookie()] = None):
    if refresh_token is None:
        raise InvalidSessionError()
    try:
        session = await session_service.refresh(refresh_token)
    except InvalidSessionError as error:
        response = ResponseService.error(error.message, error.status_code)
        response.delete_cookie(COOKIE_NAME, **COOKIE_OPTIONS)
        return response

    response = ResponseService.success(data={"access_token": session.access_token})
    set_refresh_cookie(response, session.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return response

@router.post("/logout")
async def logout(current_user: CurrentUserDep):
    # If this fails the cookie is kept, so the user can try again.
    await session_service.logout(current_user.session_id)

    response = ResponseService.no_content()
    response.delete_cookie(COOKIE_NAME, **COOKIE_OPTIONS)
    return response

@router.post("/signup")
async def signup(body: SignupRequest, session: SessionDep):
    user = await authentication_service.create_user(
        session,
        email=body.email,
        password=body.password.get_secret_value(),
        first_name=body.first_name,
        last_name=body.last_name,
    )
    return ResponseService.success(
        data={
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        },
        status_code=status.HTTP_201_CREATED,
    )
