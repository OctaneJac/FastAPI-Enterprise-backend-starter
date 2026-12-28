from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.principal import UserPrincipal
from app.modules.identity.application.token_service import TokenService
from app.modules.identity.domain.exceptions import InvalidSessionError

bearer = HTTPBearer(auto_error = False)
token_service = TokenService() # one instance, so the key cache is shared


"""Verify user dependency to be used across the app"""
async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> UserPrincipal:
    if credentials is None:
        raise InvalidSessionError()

    return await token_service.verify_access_token(credentials.credentials)

CurrentUserDep = Annotated[UserPrincipal, Depends(get_current_user)]