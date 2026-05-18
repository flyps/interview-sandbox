from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Chat, Project, ProjectMember, User


def is_project_member(session: Session, project_id: str, user_id: str) -> bool:
    return (
        session.scalar(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
            )
        )
        is not None
    )


def require_project_member(session: Session, project_id: str, user: User) -> Project:
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not is_project_member(session, project_id, user.id):
        raise HTTPException(status_code=403, detail="Project access denied")
    return project


def require_project_owner(session: Session, project_id: str, user: User) -> Project:
    project = require_project_member(session, project_id, user)
    if project.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the project owner can do that")
    return project


def require_chat_access(session: Session, chat_id: str, user: User) -> Chat:
    chat = session.get(Chat, chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    if chat.scope == "personal":
        if chat.owner_user_id != user.id:
            raise HTTPException(status_code=403, detail="Chat access denied")
        return chat
    if chat.project_id and is_project_member(session, chat.project_id, user.id):
        return chat
    raise HTTPException(status_code=403, detail="Chat access denied")
