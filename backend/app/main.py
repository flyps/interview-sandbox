from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .access import require_chat_access, require_project_member, require_project_owner
from .assistant import ASSISTANT_GRAPH, AVAILABLE_MODELS, build_langgraph_smoke_graph
from .auth import clear_session_cookie, current_user, get_or_create_user, set_session_cookie
from .db import (
    Chat,
    Estimate,
    EstimateLineItem,
    Message,
    Project,
    ProjectMember,
    ToolCall,
    User,
    get_db,
    init_db,
    session_scope,
    utcnow,
)
from .schemas import ChatCreate, ChatUpdate, LoginRequest, MemberAdd, MessageCreate, ProjectCreate
from .seed import seed
from .serializers import chat_out, message_out, project_out, tool_call_out, user_out


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="Hivemind Recruitment Sandbox", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/dev/seed")
def seed_endpoint() -> dict[str, str]:
    seed()
    return {"status": "seeded"}


@app.get("/dev/langgraph-smoke")
def langgraph_smoke() -> dict[str, Any]:
    return build_langgraph_smoke_graph().invoke({"input": "ok"})


@app.post("/auth/login")
def login(payload: LoginRequest, response: Response, session: Session = Depends(get_db)) -> dict[str, Any]:
    user = get_or_create_user(session, str(payload.email))
    set_session_cookie(response, user)
    return {"user": user_out(user), "sandbox_warning": "Local recruitment sandbox auth only. Not production-safe."}


@app.post("/auth/logout")
def logout(response: Response) -> dict[str, str]:
    clear_session_cookie(response)
    return {"status": "ok"}


@app.get("/auth/me")
def me(user: User = Depends(current_user)) -> dict[str, Any]:
    return {"user": user_out(user), "sandbox_warning": "Local recruitment sandbox auth only. Not production-safe."}


@app.get("/users")
def users(session: Session = Depends(get_db), _user: User = Depends(current_user)) -> list[dict[str, Any]]:
    return [user_out(user) for user in session.scalars(select(User).order_by(User.email)).all()]


@app.get("/users/search")
def search_users(
    email: str,
    session: Session = Depends(get_db),
    _user: User = Depends(current_user),
) -> list[dict[str, Any]]:
    return [
        user_out(user)
        for user in session.scalars(
            select(User).where(User.email.contains(email.lower().strip())).order_by(User.email).limit(10)
        ).all()
    ]


@app.get("/projects")
def list_projects(session: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    projects = session.scalars(
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id)
        .order_by(Project.created_at.desc())
    ).all()
    return [project_out(session, project) for project in projects]


@app.post("/projects")
def create_project(
    payload: ProjectCreate,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    project = Project(name=payload.name, description=payload.description, owner_user_id=user.id)
    session.add(project)
    session.flush()
    session.add(ProjectMember(project_id=project.id, user_id=user.id, role="owner"))
    session.flush()
    return project_out(session, project)


@app.get("/projects/{project_id}")
def get_project(
    project_id: str,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    project = require_project_member(session, project_id, user)
    return project_out(session, project)


@app.post("/projects/{project_id}/members")
def add_member(
    project_id: str,
    payload: MemberAdd,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    project = require_project_owner(session, project_id, user)
    member = get_or_create_user(session, str(payload.email))
    existing = session.scalar(
        select(ProjectMember).where(ProjectMember.project_id == project.id, ProjectMember.user_id == member.id)
    )
    if not existing:
        session.add(ProjectMember(project_id=project.id, user_id=member.id, role="member"))
        session.flush()
    return project_out(session, project)


@app.delete("/projects/{project_id}/members/{user_id}")
def remove_member(
    project_id: str,
    user_id: str,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    project = require_project_owner(session, project_id, user)
    if user_id == project.owner_user_id:
        raise HTTPException(status_code=400, detail="Project owner cannot be removed")
    session.execute(delete(ProjectMember).where(ProjectMember.project_id == project.id, ProjectMember.user_id == user_id))
    session.flush()
    return project_out(session, project)


@app.get("/chats")
def list_chats(session: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    project_ids = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    chats = session.scalars(
        select(Chat)
        .where((Chat.owner_user_id == user.id) | (Chat.project_id.in_(project_ids)))
        .order_by(Chat.updated_at.desc())
    ).all()
    return [chat_out(chat) for chat in chats]


@app.post("/chats")
def create_chat(
    payload: ChatCreate,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    if payload.scope == "project":
        if not payload.project_id:
            raise HTTPException(status_code=400, detail="project_id is required for project chats")
        require_project_member(session, payload.project_id, user)
        chat = Chat(title=payload.title or "New project chat", scope="project", project_id=payload.project_id)
    else:
        chat = Chat(title=payload.title or "New personal chat", scope="personal", owner_user_id=user.id)
    session.add(chat)
    session.flush()
    return chat_out(chat)


@app.get("/chats/{chat_id}")
def get_chat(chat_id: str, session: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    return chat_out(require_chat_access(session, chat_id, user))


@app.patch("/chats/{chat_id}")
def update_chat(
    chat_id: str,
    payload: ChatUpdate,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    chat = require_chat_access(session, chat_id, user)
    if payload.title:
        chat.title = payload.title
        chat.updated_at = utcnow()
    session.flush()
    return chat_out(chat)


@app.delete("/chats/{chat_id}")
def delete_chat(chat_id: str, session: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, str]:
    chat = require_chat_access(session, chat_id, user)
    estimate_ids = select(Estimate.id).where(Estimate.chat_id == chat.id)
    message_ids = select(Message.id).where(Message.chat_id == chat.id)
    session.execute(delete(EstimateLineItem).where(EstimateLineItem.estimate_id.in_(estimate_ids)))
    session.execute(delete(Estimate).where(Estimate.chat_id == chat.id))
    session.execute(delete(ToolCall).where(ToolCall.message_id.in_(message_ids)))
    session.execute(delete(Message).where(Message.chat_id == chat.id))
    session.delete(chat)
    return {"status": "deleted"}


@app.get("/chats/{chat_id}/messages")
def list_messages(
    chat_id: str,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> list[dict[str, Any]]:
    require_chat_access(session, chat_id, user)
    messages = session.scalars(select(Message).where(Message.chat_id == chat_id).order_by(Message.created_at)).all()
    return [message_out(session, message) for message in messages]


@app.post("/chats/{chat_id}/messages")
def create_message(
    chat_id: str,
    payload: MessageCreate,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    chat = require_chat_access(session, chat_id, user)
    if payload.selected_model not in AVAILABLE_MODELS:
        raise HTTPException(status_code=400, detail="Unknown model")
    message = Message(
        chat_id=chat.id,
        role="user",
        author_user_id=user.id,
        selected_model=payload.selected_model,
        content=payload.content,
        status="complete",
    )
    chat.updated_at = utcnow()
    session.add(message)
    session.flush()
    return message_out(session, message)


def stream_event(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(jsonable_encoder(data))}\n\n"


@app.post("/chats/{chat_id}/stream")
def stream_message(chat_id: str, payload: MessageCreate, user: User = Depends(current_user)) -> StreamingResponse:
    if payload.selected_model not in AVAILABLE_MODELS:
        raise HTTPException(status_code=400, detail="Unknown model")

    def generate():
        with session_scope() as session:
            db_user = session.get(User, user.id)
            if db_user is None:
                yield stream_event("error", {"error": "Unknown session user"})
                return
            chat = require_chat_access(session, chat_id, db_user)
            user_message = Message(
                chat_id=chat.id,
                role="user",
                author_user_id=db_user.id,
                selected_model=payload.selected_model,
                content=payload.content,
                status="complete",
            )
            assistant_message = Message(chat_id=chat.id, role="assistant", content="", status="streaming")
            chat.updated_at = utcnow()
            session.add_all([user_message, assistant_message])
            session.flush()
            yield stream_event("message", {"message": message_out(session, user_message)})
            yield stream_event("assistant_start", {"message": message_out(session, assistant_message)})

            final_state: dict[str, Any] = {}
            graph_input = {
                "session": session,
                "chat_id": chat.id,
                "assistant_message_id": assistant_message.id,
                "selected_model": payload.selected_model,
                "user_content": payload.content,
            }
            for mode, event in ASSISTANT_GRAPH.stream(graph_input, stream_mode=["custom", "updates"]):
                if mode == "custom" and event.get("kind") == "tool_call":
                    call = session.get(ToolCall, event["tool_call_id"])
                    if call:
                        yield stream_event("tool_call", {"tool_call": tool_call_out(call)})
                elif mode == "custom" and event.get("kind") == "chunk":
                    assistant_message.content = event["content"]
                    session.flush()
                    yield stream_event("chunk", {"message_id": assistant_message.id, "content": assistant_message.content})
                elif mode == "updates":
                    for update in event.values():
                        if isinstance(update, dict):
                            final_state.update(update)

            if final_state.get("error_text"):
                assistant_message.status = "failed"
                assistant_message.error_text = final_state["error_text"]
                session.flush()
                yield stream_event("error", {"message": message_out(session, assistant_message)})
                return

            assistant_message.status = "complete"
            assistant_message.content = final_state.get("response_text", assistant_message.content)
            chat.updated_at = utcnow()
            session.flush()
            yield stream_event("done", {"message": message_out(session, assistant_message)})

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/messages/{message_id}/tool-calls")
def get_tool_calls(
    message_id: str,
    session: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> list[dict[str, Any]]:
    message = session.get(Message, message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    require_chat_access(session, message.chat_id, user)
    calls = session.scalars(select(ToolCall).where(ToolCall.message_id == message_id).order_by(ToolCall.created_at)).all()
    return [tool_call_out(call) for call in calls]
