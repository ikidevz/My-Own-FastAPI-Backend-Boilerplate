from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # blocks mass assignment

class Credentials(Strict):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

class LoginRequest(Credentials):
    otp: str | None = Field(None, max_length=20)  # for mfa.py

class RefreshRequest(Strict):
    refresh_token: str = Field(max_length=200)

class Tokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class EmailRequest(Strict):
    email: EmailStr

class TokenRequest(Strict):
    token: str = Field(max_length=200)

class ResetRequest(TokenRequest):
    password: str = Field(min_length=12, max_length=128)

class ChangeRequest(Strict):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
