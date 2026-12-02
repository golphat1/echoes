"""Shapes for accounts, login and the Legacy record."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    role: str
    created_at: datetime


class LegacyCharacter(BaseModel):
    id: uuid.UUID
    name: str
    background: str
    colony_id: uuid.UUID
    colony_name: str
    charter_id: uuid.UUID
    charter_number: int
    charter_status: str
    ancestor_id: uuid.UUID | None


class LegacyTitle(BaseModel):
    title: str
    description: str


class LegacyOut(BaseModel):
    account: AccountOut
    characters: list[LegacyCharacter]
    memories: list[str]          # titles of memories the account's characters appear in
    stats: dict[str, int | bool]
    titles: list[LegacyTitle]
