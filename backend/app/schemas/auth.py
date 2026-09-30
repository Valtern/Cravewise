"""Bounded credential inputs and safe account responses."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class AuthInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NameUpdate(AuthInput):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        return " ".join(value.split()) if isinstance(value, str) else value


class LoginRequest(AuthInput):
    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class RegisterRequest(LoginRequest, NameUpdate):
    password: SecretStr = Field(min_length=12, max_length=128)


class RefreshRequest(AuthInput):
    refresh_token: SecretStr = Field(min_length=32, max_length=128)


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str


class SessionResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    customer: CustomerResponse
