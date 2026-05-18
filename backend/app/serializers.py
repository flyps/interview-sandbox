from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Chat, Estimate, EstimateLineItem, Message, Project, ProjectMember, ToolCall, User


def parse_json(value: str | None) -> Any:
    if not value:
        return None
    return json.loads(value)


def user_out(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "created_at": user.created_at,
    }


def project_out(session: Session, project: Project) -> dict[str, Any]:
    members = session.scalars(
        select(User)
        .join(ProjectMember, ProjectMember.user_id == User.id)
        .where(ProjectMember.project_id == project.id)
        .order_by(User.email)
    ).all()
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "owner_user_id": project.owner_user_id,
        "created_at": project.created_at,
        "members": [user_out(user) for user in members],
    }


def chat_out(chat: Chat) -> dict[str, Any]:
    return {
        "id": chat.id,
        "title": chat.title,
        "scope": chat.scope,
        "owner_user_id": chat.owner_user_id,
        "project_id": chat.project_id,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
    }


def tool_call_out(call: ToolCall) -> dict[str, Any]:
    return {
        "id": call.id,
        "message_id": call.message_id,
        "name": call.name,
        "arguments": parse_json(call.arguments_json) or {},
        "result": parse_json(call.result_json),
        "status": call.status,
        "error_text": call.error_text,
        "created_at": call.created_at,
        "completed_at": call.completed_at,
    }


def message_out(session: Session, message: Message) -> dict[str, Any]:
    calls = session.scalars(
        select(ToolCall).where(ToolCall.message_id == message.id).order_by(ToolCall.created_at)
    ).all()
    return {
        "id": message.id,
        "chat_id": message.chat_id,
        "role": message.role,
        "author_user_id": message.author_user_id,
        "selected_model": message.selected_model,
        "content": message.content,
        "status": message.status,
        "error_text": message.error_text,
        "created_at": message.created_at,
        "tool_calls": [tool_call_out(call) for call in calls],
    }


def estimate_out(session: Session, estimate: Estimate) -> dict[str, Any]:
    line_items = session.scalars(
        select(EstimateLineItem)
        .where(EstimateLineItem.estimate_id == estimate.id)
        .order_by(EstimateLineItem.created_at)
    ).all()
    return {
        "id": estimate.id,
        "chat_id": estimate.chat_id,
        "source": estimate.source,
        "title": estimate.title,
        "industry": estimate.industry,
        "short_description": estimate.short_description,
        "effort_min_md": estimate.effort_min_md,
        "effort_max_md": estimate.effort_max_md,
        "tags": [tag for tag in estimate.tags.split(",") if tag],
        "notes": estimate.notes,
        "line_items": [
            {
                "id": item.id,
                "role": item.role,
                "min_person_days": item.min_person_days,
                "max_person_days": item.max_person_days,
                "rationale": item.rationale,
            }
            for item in line_items
        ],
    }
