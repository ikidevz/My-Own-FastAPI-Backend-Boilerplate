"""The whole access policy. A role grants only what is listed here."""
from enum import StrEnum

DEFAULT_TENANT = "default"  # used when MULTI_TENANT=false

class Permission(StrEnum):
    MEMBERS_READ = "members:read"
    WEBHOOKS_MANAGE = "webhooks:manage"
    API_KEYS_MANAGE = "api_keys:manage"
    AUDIT_READ = "audit:read"
    FILES_READ = "files:read"
    FILES_WRITE = "files:write"
    MEMBERS_MANAGE = "members:manage"
    ROLES_MANAGE = "roles:manage"

# API keys may never hold these.
KEY_FORBIDDEN = frozenset({Permission.API_KEYS_MANAGE, Permission.MEMBERS_MANAGE, Permission.ROLES_MANAGE})

ROLES: dict[str, frozenset[Permission]] = {
    "user": frozenset(),
    "admin": frozenset(Permission),
}
