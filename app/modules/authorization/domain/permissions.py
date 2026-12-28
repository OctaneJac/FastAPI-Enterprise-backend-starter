from enum import StrEnum

class Permissions(StrEnum):
    ORDERS_READ = "orders:read"
    ORDERS_WRITE = "orders:write"
    USERS_MANAGE = "users-table:manage"

class Role(StrEnum):
    ADMIN = "admin"
    MEMBER = "member"

