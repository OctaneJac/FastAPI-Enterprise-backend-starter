from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    # Strength rules are enforced by WorkOS.
    password: SecretStr = Field(min_length=8, max_length=128)
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workos_id: str
    email: str
    first_name: str | None
    last_name: str | None
    created_at: datetime


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class SessionUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str  # the WorkOS user id
    email: str
    first_name: str | None
    last_name: str | None
    email_verified: bool


class LoginResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str
    refresh_token: str
    user: SessionUser
