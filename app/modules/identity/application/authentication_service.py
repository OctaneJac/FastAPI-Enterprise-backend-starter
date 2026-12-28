

from workos import AsyncWorkOSClient
from workos.user_management import AuthenticateResponse
from app.modules.identity.infrastructure.workos_errors import WorkOS_Errors

class AuthenticationService:
    def __init__(self, client: AsyncWorkOSClient) -> None:
        self._client = client

    async def login(
        self,
        email: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthenticateResponse:
        with WorkOS_Errors.handle():
            return await self._client.user_management.authenticate_with_password(
                email = email.strip().lower(),
                password = password,
                ip_address = ip_address,
                user_agent = user_agent
            )