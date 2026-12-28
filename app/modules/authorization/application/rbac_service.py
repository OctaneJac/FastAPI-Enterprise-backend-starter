import logging

from app.core.principal import UserPrincipal
from app.modules.authorization.domain.exceptions import (
    MissingPermissionError, MissingRoleError, NoOrganizationError,
)
from app.modules.authorization.domain.permissions import Permission, Role

logger = logging.getLogger(__name__)

def _roles_of(user: UserPrincipal) -> set[str]:
    # WorkOS sends `role`, and `roles` may carry several.
    return set(user.roles) | ({user.role} if user.role else set())

def require_organization(user: UserPrincipal) -> str:
    if not user.organization_id:
        raise NoOrganizationError()
    return user.organization_id

def require_permissions(user: UserPrincipal, *needed: Permission) -> None:
    """The user must have ALL of these."""
    # require_organization(user)  # no organization logic wired in by default
    missing = set(needed) - user.permissions
    if missing:
        logger.warning("User %s lacks permissions %s", user.id, sorted(missing))
        raise MissingPermissionError()

def require_any_role(user: UserPrincipal, *allowed: Role) -> None:
    """The user must have AT LEAST ONE of these."""
    # require_organization(user) # no organization logic wired in by default
    if _roles_of(user).isdisjoint(allowed):
        logger.warning("User %s lacks roles %s", user.id, sorted(allowed))
        raise MissingRoleError()