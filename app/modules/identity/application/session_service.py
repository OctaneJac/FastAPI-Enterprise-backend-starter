"""
Inspect, list and revoke sessions
"""

from contextlib import suppress

from sqlalchemy.orm import session

from workos import AsyncWorkOSClient
from workos._errors import NotFoundError
from workos.user_management import AuthenticateResponse

from app.modules.identity.infrastructure.workos_errors import WorkOS_Errors

class SessionService:
    def __init__(self, client:AsyncWorkOSClient) -> None:
        self._client= client

    async def refresh(self, refresh_token: str) -> AuthenticateResponse:
        with WorkOS_Errors.handle():
            return await self._client.user_management.authenticate_with_refresh_token(refresh_token=refresh_token)

    async def logout(self, session_id: str) -> None:
        # A session that is already gone counts as logged out.
        with WorkOS_Errors.handle(), suppress(NotFoundError):
            await self._client.user_management.revoke_session(session_id = session_id)

    """revoke a session, this function doesn't have a route yet"""
    async def revoke_session(self, session_id: str) -> None:
        with WorkOS_Errors.handle():
            await self._client.user_management.revoke_session(session_id = session_id)
