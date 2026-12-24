class UserAlreadyExistsError(Exception):
    """A user with this email already exists."""


class InvalidUserError(Exception):
    """WorkOS rejected the user data."""


class IdentityProviderError(Exception):
    """WorkOS is unreachable or failed."""


class UserNotSavedError(Exception):
    """The user could not be written to the database."""


class InvalidCredentialsError(Exception):
    """Wrong email or password."""


class EmailNotVerifiedError(Exception):
    """The email must be verified before logging in."""

    def __init__(self, message: str, pending_authentication_token: str | None) -> None:
        super().__init__(message)
        self.pending_authentication_token = pending_authentication_token


class LoginNotAllowedError(Exception):
    """WorkOS needs a step this app does not support yet, such as MFA or SSO."""


class InvalidSessionError(Exception):
    """The access token is missing, invalid, expired or belongs to no user."""
