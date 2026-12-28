"""Authentication Service
* to log a user in and verify emails
"""

from workos import AsyncWorkOSClient
from workos.user_management import AuthenticateResponse
from app.modules.identity.infrastructure.workos_errors import WorkOS_Errors
import logging
from contextlib import suppress

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from workos._errors import NotFoundError
from workos.user_management import PasswordPlaintext, UserCreateResponse

from app.modules.identity.domain.exceptions import UserNotSavedError
from app.modules.identity.infrastructure.user import Users
from app.shared.exceptions import AppError

logger = logging.getLogger(__name__)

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

    async def verify_email(
        self,
        code: str,
        pending_authentication_token: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthenticateResponse:
        """Check the emailed code. Success also logs the user in."""
        with WorkOS_Errors.verify_email():
            return await self._client.user_management.authenticate_with_email_verification(
                code=code,
                pending_authentication_token=pending_authentication_token,
                ip_address=ip_address,
                user_agent=user_agent,
            )

    async def create_user(
        self,
        session: AsyncSession,
        email: str,
        password: str,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> UserCreateResponse:
        """Create the user in WorkOS, then save a copy in our database."""
        with WorkOS_Errors.signup():
            created = await self._client.user_management.create_user(
                email=email.strip().lower(),
                password=PasswordPlaintext(password=password),
                first_name=first_name,
                last_name=last_name,
            )

        try:
            await self._save_user(session, created)
        except Exception as error:
            logger.exception("Saving WorkOS user %s failed", created.id)
            await self._delete_workos_user(created.id)
            raise UserNotSavedError("Could not create the user, please try again") from error
        return created

    async def _save_user(self, session: AsyncSession, user: UserCreateResponse) -> None:
        """Safe to run twice: inserts the row, or updates the one with this email."""
        values = {
            "workos_id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "created_at": user.created_at,
        }
        statement = insert(Users).values(**values).on_conflict_do_update(
            index_elements=[Users.email], set_=values
        )
        await session.execute(statement)
        await session.commit()

    async def _delete_workos_user(self, user_id: str) -> None:
        """Undo the signup, so the same email can sign up again."""
        try:
            with WorkOS_Errors.handle(), suppress(NotFoundError):
                await self._client.user_management.delete_user(user_id)
        except AppError:
            logger.error("Orphaned WorkOS user %s: delete it manually", user_id)

    async def forgot_password(self, email: str) -> None:
        """WorkOS emails a reset link. An unknown email looks like success."""
        with WorkOS_Errors.handle(), suppress(NotFoundError):
            await self._client.user_management.reset_password(
                email=email.strip().lower(),
                # Fail at once: the SDK would otherwise wait and retry a rate limit.
                request_options={"max_retries": 0},
            )
