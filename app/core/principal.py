"""
The user principal: who is making the current request.
"""

from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class UserPrincipal:
    id: str #WorkOS user id
    session_id: str #Session id
    client_id: str
    organization_id: str
    role: str | None = None
    roles: frozenset[str] = frozenset()
    permissions: frozenset[str] = frozenset()
    entitlements: frozenset[str] = frozenset[str]()
    

