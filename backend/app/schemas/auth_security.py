"""Small, bounded public contract for ownership proofs."""

from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field, SecretStr, field_validator

from app.schemas.auth import AuthInput, RegisterRequest


class EmailStart(AuthInput):
    email: EmailStr = Field(max_length=254)
    request_id: UUID

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class RegistrationStart(RegisterRequest):
    request_id: UUID


class CodeFinish(AuthInput):
    challenge_id: UUID
    code: SecretStr = Field(min_length=8, max_length=8)

    @field_validator("code")
    @classmethod
    def digits_only(cls, value):
        if not value.get_secret_value().isascii() or not value.get_secret_value().isdigit():
            raise ValueError("Enter the eight-digit code")
        return value


class RecoveryFinish(CodeFinish):
    password: SecretStr = Field(min_length=8, max_length=128)


class PasswordChange(AuthInput):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=8, max_length=128)


class DeviceEnrollment(AuthInput):
    credential_id: UUID | None = None


class DeviceRemoval(AuthInput):
    credential_id: UUID


class DeviceLogin(AuthInput):
    device_token: SecretStr = Field(min_length=43, max_length=43)


class ChallengeResponse(AuthInput):
    challenge_id: str
    expires_in: int
    resend_after: int
    message: str = "Check your email for a code. If it does not arrive, retry after the cooldown."


Purpose = Literal["registration", "recovery", "verification"]
