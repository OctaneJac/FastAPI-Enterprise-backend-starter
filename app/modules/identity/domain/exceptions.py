from fastapi import status

from app.shared.exceptions import AppError


class UserAlreadyExistsError(AppError):
    """A user with this email already exists."""

    status_code = status.HTTP_409_CONFLICT
    message = "A user with this email already exists"


class InvalidUserError(AppError):
    """WorkOS rejected the user data."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    message = "Invalid user data"


class IdentityProviderError(AppError):
    """WorkOS is unreachable or failed."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = "Identity provider is unavailable"


class UserNotSavedError(AppError):
    """The user could not be written to the database."""
    
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = "The user could not be saved"


class InvalidCredentialsError(AppError):
    """Wrong email or password."""

    status_code = status.HTTP_401_UNAUTHORIZED
    message = "Invalid email or password"


class InvalidCodeError(AppError):
    """Wrong or expired email verification code."""

    status_code = status.HTTP_400_BAD_REQUEST
    message = "Invalid or expired code"


class EmailNotVerifiedError(AppError):
    """The email must be verified before logging in."""

    status_code = status.HTTP_403_FORBIDDEN
    message = "Verify your email to log in"


class LoginNotAllowedError(AppError):
    """WorkOS needs a step this app does not support yet, such as MFA or SSO."""

    status_code = status.HTTP_403_FORBIDDEN
    message = "This account needs another way to log in"


class TooManyRequestsError(AppError):
    """WorkOS rate limited us."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    message = "Too many requests, try again in a minute"


class InvalidSessionError(AppError):
    """The access token is missing, invalid, expired or belongs to no user."""

    status_code = status.HTTP_401_UNAUTHORIZED
    message = "Not authenticated"
    headers = {"WWW-Authenticate": "Bearer"}
