"""The one place where WorkOS and token errors become app errors."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import jwt
from workos._errors import (
    APIError,
    AuthenticationFlowError,
    EmailVerificationRequiredError,
    RateLimitExceededError,
    WorkOSError,
    BadRequestError,
    ConflictError,
    UnprocessableEntityError,
)

from app.modules.identity.domain.exceptions import (
    EmailNotVerifiedError,
    IdentityProviderError,
    InvalidCodeError,
    InvalidCredentialsError,
    InvalidSessionError,
    LoginNotAllowedError,
    UserAlreadyExistsError,
    InvalidUserError,
    TooManyRequestsError,
)

logger = logging.getLogger(__name__)

# Error codes WorkOS sends back.
EMAIL_TAKEN = "email_not_available"
WRONG_CREDENTIALS = "invalid_credentials"
SESSION_ENDED = "invalid_grant"
BAD_CLIENT = "invalid_client"
PROVIDER_UNAVAILABLE = "Identity provider is unavailable"


def _error_codes(error: APIError) -> set[str]:
    codes = {error.code, error.error}
    for item in error.errors or []:
        if isinstance(item, dict):
            codes.add(item.get("code"))
    return {code for code in codes if code}


class WorkOS_Errors:
    @staticmethod
    @contextmanager
    def handle() -> Iterator[None]:
        """Wrap any WorkOS call or token check:

            with WorkOS_Errors.handle():
                await client.user_management...

        Order matters below: subclasses come before their parents.
        """
        try:
            yield

        except EmailVerificationRequiredError as error:
            raise EmailNotVerifiedError(
                "Verify your email to log in",
                pending_authentication_token=error.pending_authentication_token,
            ) from error

        except AuthenticationFlowError as error:
            raise LoginNotAllowedError("This account needs another way to log in") from error

        except RateLimitExceededError as error:
            raise TooManyRequestsError("Too many requests, try again in a minute") from error

        except APIError as error:
            codes = _error_codes(error)
            if SESSION_ENDED in codes:
                raise InvalidSessionError("Session expired, log in again") from error
            if EMAIL_TAKEN in codes:
                raise UserAlreadyExistsError("A user with this email already exists") from error
            # A 401 is also how a bad API key shows up, so go by the code, not the status.
            if WRONG_CREDENTIALS in codes:
                raise InvalidCredentialsError("Invalid email or password") from error
            logger.exception("WorkOS call failed")
            raise IdentityProviderError(PROVIDER_UNAVAILABLE) from error

        except WorkOSError as error:
            logger.exception("WorkOS call failed")
            raise IdentityProviderError(PROVIDER_UNAVAILABLE) from error

        except jwt.PyJWKClientConnectionError as error:
            logger.exception("Could not download the WorkOS signing keys")
            raise IdentityProviderError(PROVIDER_UNAVAILABLE) from error

        except jwt.PyJWTError as error:
            raise InvalidSessionError("Invalid or expired token") from error

    @staticmethod
    @contextmanager
    def signup() -> Iterator[None]:
        """handle(), plus: a rejected create_user call is the caller's bad data."""
        with WorkOS_Errors.handle():
            try:
                yield
            except (BadRequestError, ConflictError, UnprocessableEntityError) as error:
                codes = _error_codes(error)
                if EMAIL_TAKEN in codes:
                    raise  # handle() turns this into a 409
                raise InvalidUserError(", ".join(sorted(codes)) or "Invalid user data") from error

    @staticmethod
    @contextmanager
    def verify_email() -> Iterator[None]:
        """handle(), plus: a rejected code or pending token is the caller's to fix."""
        with WorkOS_Errors.handle():
            try:
                yield
            except (BadRequestError, UnprocessableEntityError) as error:
                if BAD_CLIENT in _error_codes(error):
                    raise  # our own credentials are wrong, not the code
                raise InvalidCodeError("Invalid or expired code, log in again to get a new one") from error
