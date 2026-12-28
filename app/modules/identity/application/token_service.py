"""
Verify JWTs and refresh tokens
"""

import asyncio, jwt

from app.core.principal import UserPrincipal
from app.core.settings import get_settings
from app.modules.identity.domain.exceptions import (
    IdentityProviderError,
    InvalidSessionError,
)
from app.modules.identity.infrastructure.workos_client import jwks_url

class TokenService:

    def __init__(self) -> None:
        settings = get_settings()
        self._client_id = settings.WORKOS_CLIENT_ID
        self._issuer = settings.WORKOS_ISSUER or (f"https://api.workos.com/user_management/{self._client_id}")

        # Public keys are downloaded on first use, then cached for an hour.
        self._jwks_client = jwt.PyJWKClient(jwks_url, lifespan=3600)

    async def verify_access_token(self, token: str) -> UserPrincipal:
        try:
            #Downloading public keys is a blocking event, so move it off the event loop
            key = await asyncio.to_thread(
                self._jwks_client.get_signing_key_from_jwt, token
            )
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                issuer=self._issuer,
                options={"require": ["exp", "iss", "sub", "sid", "client_id"]},
            )
        except jwt.PyJWKClientConnectionError as error:
            raise IdentityProviderError("Identity provider is unavailable") from error
        except jwt.PyJWTError as error:
            raise InvalidSessionError("Invalid or expired token") from error    
        
        if claims["client_id"] != self._client_id:
            raise InvalidSessionError("Invalid or expired token")
        
        return UserPrincipal(
            id=claims["sub"],
            session_id=claims["sid"],
            client_id=claims["client_id"],
            organization_id=claims.get("org_id"),
            role=claims.get("role"),
            roles=frozenset(claims.get("roles", [])),
            permissions=frozenset(claims.get("permissions", [])),
            entitlements=frozenset(claims.get("entitlements", [])),
        )

    
    
