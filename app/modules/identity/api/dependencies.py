from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.principal import UserPrincipal
from app.modules.identity.application.token_service import TokenService
from app.modules.identity.domain.exceptions import (
    IdentityProviderError,
    InvalidSessionError,
)

bearer = HTTPBearer(auto_error = False)
token_service = TokenService() # one instance, so the key cache is shared

async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> UserPrincipal:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "not authenticated",
        headers = {"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        return await token_service.verify_access_token(credentials.credentials)
    except InvalidSessionError as error:
        raise unauthorized from error
    except IdentityProviderError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


CurrentUserDep = Annotated[UserPrincipal, Depends(get_current_user)]