from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable
from typing import Any, TypedDict

import anthropic
from langgraph.config import get_stream_writer
from langgraph.graph import END, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Message, ToolCall
from .estimate_tools import run_tool
from .serializers import parse_json

AVAILABLE_MODELS = ["claude-4-6-sonnet", "mock-fast"]
ANTHROPIC_MODEL_FALLBACK = "claude-sonnet-4-5-20250929"
SYSTEM_PROMPT = (
    "You are Hivemind Sandbox, a project-estimation assistant for fictional software projects.\n"
    "Keep responses sanitized. Do not imply access to Flyps internal data, real clients, private prompts, "
    "or production integrations.\n"
    "Use the provided sandbox tool results as context when they are present. Be concise, practical, "
    "and ask clarifying questions when scope is missing."
)


class AssistantState(TypedDict, total=False):
    session: Session
    chat_id: str
    assistant_message_id: str
    selected_model: str
    user_content: str
    recent_messages: list[dict[str, str]]
    route: str
    tool_call_ids: list[str]
    response_text: str
    error_text: str | None
    context_loaded: bool
    persisted: bool


AnthropicClientFactory = Callable[[], Any]
_anthropic_client_factory: AnthropicClientFactory | None = None


def set_anthropic_client_factory(factory: AnthropicClientFactory | None) -> None:
    global _anthropic_client_factory
    _anthropic_client_factory = factory


def get_anthropic_model() -> str:
    return os.getenv("ANTHROPIC_MODEL", ANTHROPIC_MODEL_FALLBACK)


def get_anthropic_client() -> Any:
    if _anthropic_client_factory:
        return _anthropic_client_factory()
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set. Export it before using claude-4-6-sonnet.")
    return anthropic.Anthropic(api_key=api_key)


def select_tool_plan(content: str, *, selected_model: str = "mock-fast") -> list[tuple[str, dict[str, Any]]]:
    lowered = content.lower()
    if "fail tool" in lowered:
        return [("estimate_get", {"estimate_id": "missing-estimate-id"})]

    plan: list[tuple[str, dict[str, Any]]] = [
        ("history_search", {"query": content, "limit": 3}),
    ]
    if selected_model != "mock-fast":
        return plan

    if any(word in lowered for word in ["estimate", "scope", "project", "build", "mvp"]):
        title = " ".join(content.strip().split()[:8]).strip(" .?!") or "Sandbox Estimate"
        plan.extend(
            [
                (
                    "estimate_create",
                    {
                        "chat_id": None,
                        "title": f"{title} Estimate",
                        "assumptions": [
                            "Fictional project-estimation exercise.",
                            "One discovery pass is included before implementation.",
                        ],
                    },
                ),
                (
                    "estimate_add_line_item",
                    {
                        "estimate_id": "__last_estimate__",
                        "role": "Senior Python + LLM Engineer",
                        "min_person_days": 4,
                        "max_person_days": 7,
                        "rationale": "Backend orchestration, deterministic tool behavior, and integration tests.",
                    },
                ),
                (
                    "estimate_add_line_item",
                    {
                        "estimate_id": "__last_estimate__",
                        "role": "Product Engineer",
                        "min_person_days": 3,
                        "max_person_days": 5,
                        "rationale": "Chat UI, project sharing, and structured tool widgets.",
                    },
                ),
            ]
        )
    return plan


def build_response_text(tool_count: int, failed_count: int) -> str:
    if failed_count:
        return (
            "I hit a sandbox tool error while processing that request. "
            "The failed tool call is stored with its arguments and error text so it can be retried or debugged."
        )
    if tool_count > 1:
        return (
            "I searched similar seeded estimates and created a rough draft estimate. "
            "The current range is intentionally coarse; next I would ask about integrations, data sources, roles, "
            "and timeline constraints."
        )
    return (
        "I searched the sandbox estimate history and found the closest fictional examples. "
        "Share a few scope details and I can turn this into a draft estimate."
    )


def recent_context(session: Session, chat_id: str, *, exclude_message_id: str | None = None) -> list[Message]:
    messages = session.scalars(
        select(Message).where(Message.chat_id == chat_id).order_by(Message.created_at.desc()).limit(8)
    ).all()
    return [message for message in reversed(messages) if message.id != exclude_message_id]


def load_chat_context(state: AssistantState) -> AssistantState:
    messages = recent_context(
        state["session"],
        state["chat_id"],
        exclude_message_id=state["assistant_message_id"],
    )
    state["recent_messages"] = [
        {"role": message.role, "content": message.content}
        for message in messages
        if message.role in {"user", "assistant"} and message.content.strip()
    ]
    state["context_loaded"] = True
    return state


def route_or_answer(state: AssistantState) -> AssistantState:
    state["route"] = "mock" if state["selected_model"] == "mock-fast" else "anthropic"
    return state


def call_tools(state: AssistantState) -> AssistantState:
    session = state["session"]
    writer = get_stream_writer()
    tool_call_ids: list[str] = []
    last_estimate_id: str | None = None
    for name, arguments in select_tool_plan(state["user_content"], selected_model=state["selected_model"]):
        concrete_args = dict(arguments)
        if concrete_args.get("chat_id") is None and name == "estimate_create":
            concrete_args["chat_id"] = state["chat_id"]
        if concrete_args.get("estimate_id") == "__last_estimate__":
            concrete_args["estimate_id"] = last_estimate_id or "missing-estimate-id"

        call = run_tool(session, state["assistant_message_id"], name, concrete_args)
        tool_call_ids.append(call.id)
        if name == "estimate_create" and call.status == "complete" and call.result_json:
            last_estimate_id = json.loads(call.result_json)["id"]
        writer({"kind": "tool_call", "tool_call_id": call.id})

    state["tool_call_ids"] = tool_call_ids
    return state


def generate_mock_response(state: AssistantState) -> AssistantState:
    session = state["session"]
    tool_calls = [session.get(ToolCall, tool_call_id) for tool_call_id in state.get("tool_call_ids", [])]
    failed_count = sum(1 for call in tool_calls if call is not None and call.status == "failed")
    response_text = build_response_text(len(tool_calls), failed_count)
    writer = get_stream_writer()
    running = ""
    for token in response_text.split(" "):
        running = f"{running} {token}".strip()
        writer({"kind": "chunk", "content": running})
        time.sleep(0.02)
    state["response_text"] = response_text
    state["error_text"] = None
    return state


def tool_context_for_prompt(session: Session, tool_call_ids: Iterable[str]) -> str:
    summaries: list[str] = []
    for tool_call_id in tool_call_ids:
        call = session.get(ToolCall, tool_call_id)
        if not call:
            continue
        result = parse_json(call.result_json)
        summaries.append(
            json.dumps(
                {
                    "name": call.name,
                    "status": call.status,
                    "arguments": parse_json(call.arguments_json),
                    "result": result,
                    "error": call.error_text,
                },
                default=str,
            )
        )
    if not summaries:
        return "No sandbox tool results were produced for this turn."
    return "\n".join(summaries)


def anthropic_messages(state: AssistantState) -> list[dict[str, str]]:
    messages = [
        {"role": item["role"], "content": item["content"]}
        for item in state.get("recent_messages", [])
        if item["role"] in {"user", "assistant"}
    ]
    if not messages or messages[-1]["role"] != "user" or messages[-1]["content"] != state["user_content"]:
        messages.append({"role": "user", "content": state["user_content"]})
    return messages


def generate_anthropic_response(state: AssistantState) -> AssistantState:
    writer = get_stream_writer()
    try:
        client = get_anthropic_client()
        tool_context = tool_context_for_prompt(state["session"], state.get("tool_call_ids", []))
        system = f"{SYSTEM_PROMPT}\n\nSandbox tool results for this turn:\n{tool_context}"
        running = ""
        with client.messages.stream(
            model=get_anthropic_model(),
            max_tokens=int(os.getenv("ANTHROPIC_MAX_TOKENS", "700")),
            system=system,
            messages=anthropic_messages(state),
        ) as stream:
            for text in stream.text_stream:
                running += text
                writer({"kind": "chunk", "content": running})
        state["response_text"] = running.strip()
        state["error_text"] = None
    except Exception as exc:
        state["response_text"] = ""
        state["error_text"] = str(exc)
    return state


def choose_generation_path(state: AssistantState) -> str:
    return "generate_mock_response" if state["route"] == "mock" else "generate_anthropic_response"


def persist_result(state: AssistantState) -> AssistantState:
    state["persisted"] = True
    return state


def build_assistant_graph():
    graph = StateGraph(AssistantState)
    graph.add_node("load_chat_context", load_chat_context)
    graph.add_node("route_or_answer", route_or_answer)
    graph.add_node("call_tools", call_tools)
    graph.add_node("generate_mock_response", generate_mock_response)
    graph.add_node("generate_anthropic_response", generate_anthropic_response)
    graph.add_node("persist_result", persist_result)
    graph.set_entry_point("load_chat_context")
    graph.add_edge("load_chat_context", "route_or_answer")
    graph.add_edge("route_or_answer", "call_tools")
    graph.add_conditional_edges(
        "call_tools",
        choose_generation_path,
        {
            "generate_mock_response": "generate_mock_response",
            "generate_anthropic_response": "generate_anthropic_response",
        },
    )
    graph.add_edge("generate_mock_response", "persist_result")
    graph.add_edge("generate_anthropic_response", "persist_result")
    graph.add_edge("persist_result", END)
    return graph.compile()


ASSISTANT_GRAPH = build_assistant_graph()


def build_langgraph_smoke_graph():
    graph = StateGraph(dict)

    def smoke(state: dict[str, Any]) -> dict[str, Any]:
        state["graph"] = "ok"
        state["chat_graph_nodes"] = [
            "load_chat_context",
            "route_or_answer",
            "call_tools",
            "generate_mock_response",
            "generate_anthropic_response",
            "persist_result",
        ]
        return state

    graph.add_node("smoke", smoke)
    graph.set_entry_point("smoke")
    graph.add_edge("smoke", END)
    return graph.compile()
