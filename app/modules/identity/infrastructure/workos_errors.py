"""Translates WorkOS SDK errors into our domain errors.

The only file that knows WorkOS error types and codes: when WorkOS changes
them, change it here. Wrap each SDK call in the matching context manager.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import jwt
from workos._errors import (
    APIError,
    AuthenticationError,
    AuthenticationFlowError,
    BadRequestError,
    ConflictError,
    EmailVerificationRequiredError,
    NotFoundError,
    UnprocessableEntityError,
    WorkOSError,
)

from app.modules.identity.domain.exceptions import (
    EmailNotVerifiedError,
    IdentityProviderError,
    InvalidCredentialsError,
    InvalidSessionError,
    InvalidUserError,
    LoginNotAllowedError,
    UserAlreadyExistsError,
)

logger = logging.getLogger(__name__)

# Error codes WorkOS sends back.
EMAIL_TAKEN = "email_not_available"
WRONG_CREDENTIALS = "invalid_credentials"
BAD_CLIENT = {"invalid_client", "unauthorized_client"}


def _error_codes(error: APIError) -> set[str]:
    codes = {error.code, error.error}
    for item in error.errors or []:
        if isinstance(item, dict):
            codes.add(item.get("code"))
    return {code for code in codes if code}


@contextmanager
def provider_errors(operation: str) -> Iterator[None]:
    """For any call: whatever is left over is a provider failure, not the caller's."""
    try:
        yield
    except WorkOSError as error:
        logger.exception("WorkOS %s failed", operation)
        raise IdentityProviderError("Identity provider unavailable") from error


@contextmanager
def signup_errors() -> Iterator[None]:
    with provider_errors("signup"):
        try:
            yield
        except (BadRequestError, ConflictError, UnprocessableEntityError) as error:
            codes = _error_codes(error)
            if EMAIL_TAKEN in codes:
                raise UserAlreadyExistsError("A user with this email already exists") from error
            raise InvalidUserError(", ".join(sorted(codes)) or error.message) from error


@contextmanager
def login_errors() -> Iterator[None]:
    with provider_errors("login"):
        try:
            yield
        except EmailVerificationRequiredError as error:
            raise EmailNotVerifiedError(
                "Verify your email to log in", error.pending_authentication_token
            ) from error
        except AuthenticationFlowError as error:
            raise LoginNotAllowedError("This account needs another way to log in") from error
        except (AuthenticationError, BadRequestError, NotFoundError, UnprocessableEntityError) as error:
            codes = _error_codes(error)
            # A 401 is also how a bad API key shows up: let that one fall through.
            bad_api_key = isinstance(error, AuthenticationError) and WRONG_CREDENTIALS not in codes
            if bad_api_key or codes & BAD_CLIENT:
                raise
            raise InvalidCredentialsError("Invalid email or password") from error


@contextmanager
def token_errors() -> Iterator[None]:
    """Access tokens are verified with PyJWT against the WorkOS public keys."""
    try:
        yield
    except jwt.PyJWKClientConnectionError as error:
        logger.exception("Could not download the WorkOS signing keys")
        raise IdentityProviderError("Identity provider unavailable") from error
    except jwt.PyJWTError as error:
        raise InvalidSessionError("Invalid or expired token") from error


@contextmanager
def current_user_errors() -> Iterator[None]:
    with provider_errors("get_user"):
        try:
            yield
        except NotFoundError as error:
            raise InvalidSessionError("This user no longer exists") from error


@contextmanager
def logout_errors() -> Iterator[None]:
    with provider_errors("revoke_session"):
        try:
            yield
        except NotFoundError:
            pass  # the session has already ended
