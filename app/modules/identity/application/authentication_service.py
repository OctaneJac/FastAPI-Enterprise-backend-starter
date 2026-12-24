"""Identity use cases."""

import logging

from sqlalchemy.ext.asyncio import AsyncSession
from workos import AsyncWorkOSClient
from workos.user_management import AuthenticateResponse, PasswordPlaintext

from app.modules.identity.domain.exceptions import (
    IdentityProviderError,
    UserNotSavedError,
)
from app.modules.identity.infrastructure.user import Users
from app.modules.identity.infrastructure.workos_errors import (
    login_errors,
    provider_errors,
    signup_errors,
)

logger = logging.getLogger(__name__)


class AuthenticationService:
    def __init__(self, client: AsyncWorkOSClient, session: AsyncSession) -> None:
        self._client = client
        self._session = session

    async def signup(
        self,
        email: str,
        password: str,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> Users:
        """Create the user in WorkOS, then save a copy in our database."""
        with signup_errors():
            created = await self._client.user_management.create_user(
                email=email.strip().lower(),
                password=PasswordPlaintext(password=password),
                first_name=first_name,
                last_name=last_name,
            )

        user = Users(
            workos_id=created.id,
            email=created.email,
            first_name=created.first_name,
            last_name=created.last_name,
            created_at=created.created_at,
        )
        try:
            self._session.add(user)
            await self._session.commit()
        except Exception as error:
            logger.exception("Saving WorkOS user %s failed", created.id)
            await self._delete_workos_user(created.id)
            raise UserNotSavedError("Could not create the user, please try again") from error
        return user

    async def login(
        self,
        email: str,
        password: str,
    ) -> AuthenticateResponse:
        """Check the password with WorkOS and return the session tokens."""
        with login_errors():
            return await self._client.user_management.authenticate_with_password(
                email=email.strip().lower(),
                password=password,
                # ip_address=ip_address,  # used by WorkOS to detect abuse
                # user_agent=user_agent,
            )

    async def _delete_workos_user(self, workos_id: str) -> None:
        """Undo the WorkOS signup, so the same email can sign up again."""
        try:
            with provider_errors("delete_user"):
                await self._client.user_management.delete_user(workos_id)
        except IdentityProviderError:
            logger.error("Orphaned WorkOS user %s: delete it manually", workos_id)
