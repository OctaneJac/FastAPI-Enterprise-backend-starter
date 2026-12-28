from fastapi import Depends

from app.core.principal import UserPrincipal
from app.modules.authorization.application import rbac_service
from app.modules.authorization.domain.permissions import Permission, Role
from app.modules.identity.api.dependencies import CurrentUserDep

def RequirePermissions(*needed: Permission):
    async def check(user: CurrentUserDep) -> UserPrincipal:
        rbac_service.require_permissions(user, *needed)
        return user
    return Depends(check)

def RequireAnyRole(*allowed: Role):
    async def check(user: CurrentUserDep) -> UserPrincipal:
        rbac_service.require_any_role(user, *allowed)
        return user
    return Depends(check)

