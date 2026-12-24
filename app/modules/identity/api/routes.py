from fastapi import APIRouter, HTTPException, Request, Response, status

from app.modules.identity.api.dependencies import (
    AuthenticationServiceDep,
    CurrentUserDep,
    SessionServiceDep,
    unauthorized,
)
from app.modules.identity.api.schemas import (
    LoginRequest,
    LoginResponse,
    SessionUser,
    SignupRequest,
    UserResponse,
)
from app.modules.identity.domain.exceptions import (
    EmailNotVerifiedError,
    IdentityProviderError,
    InvalidCredentialsError,
    InvalidSessionError,
    InvalidUserError,
    LoginNotAllowedError,
    UserAlreadyExistsError,
    UserNotSavedError,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest, service: AuthenticationServiceDep):
    try:
        return await service.signup(
            email=body.email,
            password=body.password.get_secret_value(),
            first_name=body.first_name,
            last_name=body.last_name,
        )
    except UserAlreadyExistsError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    except InvalidUserError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    except (IdentityProviderError, UserNotSavedError) as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    service: AuthenticationServiceDep,
):
    try:
        session = await service.login(
            email=body.email,
            password=body.password.get_secret_value(),
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
    except InvalidCredentialsError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(error)) from error
    except EmailNotVerifiedError as error:
        detail = {
            "message": str(error),
            "pending_authentication_token": error.pending_authentication_token,
        }
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail) from error
    except LoginNotAllowedError as error:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(error)) from error
    except IdentityProviderError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
    response.headers["Cache-Control"] = "no-store"  # the body holds tokens
    return session


@router.get("/me", response_model=SessionUser)
async def me(current_user: CurrentUserDep, service: SessionServiceDep):
    try:
        return await service.get_user(current_user)
    except InvalidSessionError as error:
        raise unauthorized(str(error)) from error
    except IdentityProviderError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(current_user: CurrentUserDep, service: SessionServiceDep) -> None:
    try:
        await service.logout(current_user)
    except IdentityProviderError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
