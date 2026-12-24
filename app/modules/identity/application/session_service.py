"""Use cases for a logged-in session."""

import asyncio

import jwt
from workos import AsyncWorkOSClient
from workos.user_management import User

from app.modules.identity.domain.current_user import CurrentUser
from app.modules.identity.infrastructure.workos_errors import (
    current_user_errors,
    logout_errors,
    token_errors,
)


class SessionService:
    def __init__(self, client: AsyncWorkOSClient, jwks_client: jwt.PyJWKClient) -> None:
        self._client = client
        self._jwks_client = jwks_client

    async def authenticate(self, access_token: str) -> CurrentUser:
        """Verify the token's signature and expiry. No API call once keys are cached."""
        with token_errors():
            # PyJWKClient is blocking when it has to download the keys.
            key = await asyncio.to_thread(
                self._jwks_client.get_signing_key_from_jwt, access_token
            )
            claims = jwt.decode(
                access_token,
                key.key,
                algorithms=["RS256"],
                options={"require": ["exp", "sub", "sid"], "verify_aud": False},
            )
        return CurrentUser(
            id=claims["sub"],
            session_id=claims["sid"],
            org_id=claims.get("org_id"),
            permissions=frozenset(claims.get("permissions", [])),
        )

    async def get_user(self, current_user: CurrentUser) -> User:
        """The full profile, which the token does not carry."""
        with current_user_errors():
            return await self._client.user_management.get_user(current_user.id)

    async def logout(self, current_user: CurrentUser) -> None:
        """End the session in WorkOS, so its refresh token stops working."""
        with logout_errors():
            await self._client.user_management.revoke_session(
                session_id=current_user.session_id
            )
