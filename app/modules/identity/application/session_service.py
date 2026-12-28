"""
Inspect, list and revoke sessions
"""

from sqlalchemy.orm import session
from workos import AsyncWorkOSClient
from workos._errors import BadRequestError, NotFoundError, WorkOSError
from workos.user_management import AuthenticateResponse

from app.modules.identity.domain.exceptions import (
    IdentityProviderError,
    InvalidSessionError,
)

class SessionService:
    def __init__(self, client:AsyncWorkOSClient) -> None:
        self._client= client

    async def refresh(self, refresh_token: str) -> AuthenticateResponse:
        try:
            return await self._client.user_management.authenticate_with_refresh_token(refresh_token=refresh_token)
        except BadRequestError as error:
            if error.error == "invalid_grant":
                raise InvalidSessionError("Session expired, log in again") from error
            raise IdentityProviderError("Identity provider is unavailable") from error
        except WorkOSError as error:
            raise IdentityProviderError("Identity provider is unavailable") from error

    async def logout(self, session_id: str) -> None:
        try:
            await self._client.user_management.revoke_session(session_id = session_id)
        except NotFoundError:
            pass
        except WorkOSError as error:
            raise IdentityProviderError("Identity provider is unavailable") from error
