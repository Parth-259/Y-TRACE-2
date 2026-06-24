"""User + role model."""

from datetime import UTC, datetime
from enum import Enum

from sqlmodel import Field, SQLModel


class Role(str, Enum):
    scientist = "scientist"
    supervisor = "supervisor"
    field = "field"


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    full_name: str
    role: Role = Field(default=Role.scientist)
    lab_id: str = Field(default="LAB-DEL-01")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
