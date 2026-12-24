"""WorkOS SDK client. Configuration only; API calls belong in the adapters."""

from jwt import PyJWKClient
from workos import AsyncWorkOSClient

from app.core.settings import get_settings

settings = get_settings()

async_client = AsyncWorkOSClient(
    api_key=settings.WORKOS_API_KEY,
    client_id=settings.WORKOS_CLIENT_ID,
)

# Public keys for verifying access tokens. Downloaded on first use, then cached.
jwks_client = PyJWKClient(async_client.user_management.get_jwks_url())
