from pydantic import BaseModel, EmailStr, SecretStr, Field

class LoginRequest(BaseModel):
    email: EmailStr
    password: SecretStr

class SignupRequest(BaseModel):
    email: EmailStr
    password: SecretStr
    first_name: str | None = Field(None, max_length=100)
    last_name: str | None = Field(None, max_length=100)

class VerifyEmailRequest(BaseModel):
    pending_authentication_token: str = Field(min_length=1)
    code: str = Field(min_length=1)

class ForgotPasswordRequest(BaseModel):
    email: EmailStr
