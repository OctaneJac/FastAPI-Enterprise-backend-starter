from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CurrentUser:
    """Whoever is making this request, as stated by their access token."""

    id: str  # the WorkOS user id
    session_id: str
    org_id: str | None = None
    permissions: frozenset[str] = frozenset()
