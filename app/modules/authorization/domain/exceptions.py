from fastapi import status
from app.shared.exceptions import AppError 

class AuthorizationError(AppError):
    """Logged in, but not allowed"""
    status_code = status.HTTP_403_FORBIDDEN
    message = "You do not have permission to do this"

class MissingPermissionError(AuthorizationError):
    pass

class MissingRoleError(AuthorizationError):
    pass

class NoOrganizationError(AuthorizationError):
    message = "You need to belong to an organization to do this"

