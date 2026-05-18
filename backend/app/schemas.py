from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def email_shape(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter an email address")
        return normalized


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    display_name: str
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    owner_user_id: str
    created_at: datetime
    members: list[UserOut]


class MemberAdd(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def email_shape(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter an email address")
        return normalized


class ChatCreate(BaseModel):
    title: str | None = None
    scope: Literal["personal", "project"] = "personal"
    project_id: str | None = None


class ChatUpdate(BaseModel):
    title: str | None = None


class ChatOut(BaseModel):
    id: str
    title: str
    scope: str
    owner_user_id: str | None
    project_id: str | None
    created_at: datetime
    updated_at: datetime


class MessageCreate(BaseModel):
    content: str = Field(min_length=1)
    selected_model: str = "mock-fast"


class ToolCallOut(BaseModel):
    id: str
    message_id: str
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any] | None
    status: str
    error_text: str | None
    created_at: datetime
    completed_at: datetime | None


class MessageOut(BaseModel):
    id: str
    chat_id: str
    role: str
    author_user_id: str | None
    selected_model: str | None
    content: str
    status: str
    error_text: str | None
    created_at: datetime
    tool_calls: list[ToolCallOut] = []


class EstimateOut(BaseModel):
    id: str
    chat_id: str | None
    source: str
    title: str
    industry: str
    short_description: str
    effort_min_md: float
    effort_max_md: float
    tags: list[str]
    notes: str
    line_items: list[dict[str, Any]]
