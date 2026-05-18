from __future__ import annotations

import json
import math
import re
from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Estimate, EstimateLineItem, ToolCall, utcnow
from .serializers import estimate_out


def recompute_estimate_totals(session: Session, estimate: Estimate) -> Estimate:
    items = session.scalars(select(EstimateLineItem).where(EstimateLineItem.estimate_id == estimate.id)).all()
    estimate.effort_min_md = sum(item.min_person_days for item in items)
    estimate.effort_max_md = sum(item.max_person_days for item in items)
    estimate.updated_at = utcnow()
    session.flush()
    return estimate


def estimate_create(
    session: Session,
    *,
    chat_id: str | None,
    tool_call_id: str | None,
    title: str,
    assumptions: list[str] | None = None,
    industry: str = "Software",
    **_: Any,
) -> dict[str, Any]:
    estimate = Estimate(
        chat_id=chat_id,
        created_by_tool_call_id=tool_call_id,
        source="tool_created",
        title=title,
        industry=industry,
        short_description="Draft project estimate created inside the recruitment sandbox.",
        tags="draft,sandbox,estimate",
        notes="\n".join(assumptions or ["Fictional project.", "Discovery scope is intentionally small."]),
    )
    session.add(estimate)
    session.flush()
    return estimate_out(session, estimate)


def estimate_add_line_item(
    session: Session,
    *,
    estimate_id: str,
    role: str,
    min_person_days: float,
    max_person_days: float,
    rationale: str,
    **_: Any,
) -> dict[str, Any]:
    estimate = session.get(Estimate, estimate_id)
    if not estimate:
        raise ValueError("Estimate not found")
    if min_person_days < 0 or max_person_days < min_person_days:
        raise ValueError("Invalid effort range")
    session.add(
        EstimateLineItem(
            estimate_id=estimate.id,
            role=role,
            min_person_days=min_person_days,
            max_person_days=max_person_days,
            rationale=rationale,
        )
    )
    session.flush()
    recompute_estimate_totals(session, estimate)
    return estimate_out(session, estimate)


def estimate_list(session: Session, **_: Any) -> dict[str, Any]:
    estimates = session.scalars(select(Estimate).order_by(Estimate.updated_at.desc())).all()
    return {"estimates": [estimate_out(session, estimate) for estimate in estimates]}


def estimate_get(session: Session, *, estimate_id: str, **_: Any) -> dict[str, Any]:
    estimate = session.get(Estimate, estimate_id)
    if not estimate:
        raise ValueError("Estimate not found")
    return estimate_out(session, estimate)


def tokenize(text: str) -> Counter[str]:
    return Counter(re.findall(r"[a-z0-9]+", text.lower()))


def history_search(session: Session, *, query: str, limit: int = 5, **_: Any) -> dict[str, Any]:
    query_tokens = tokenize(query)
    estimates = session.scalars(select(Estimate)).all()
    matches: list[dict[str, Any]] = []
    for estimate in estimates:
        haystack = " ".join(
            [
                estimate.title,
                estimate.industry,
                estimate.short_description,
                estimate.tags,
                estimate.notes,
            ]
        )
        tokens = tokenize(haystack)
        overlap = sum(min(query_tokens[word], tokens[word]) for word in query_tokens)
        score = overlap / math.sqrt(max(1, sum(tokens.values())))
        if score > 0 or not query_tokens:
            matches.append(
                {
                    "estimate_id": estimate.id,
                    "title": estimate.title,
                    "source": estimate.source,
                    "effort_range_md": [estimate.effort_min_md, estimate.effort_max_md],
                    "similarity_reason": f"Matched {overlap} keyword(s) in title, tags, or notes.",
                    "score": round(score, 4),
                }
            )
    matches.sort(key=lambda item: item["score"], reverse=True)
    return {"matches": matches[:limit]}


TOOL_REGISTRY = {
    "estimate_create": estimate_create,
    "estimate_add_line_item": estimate_add_line_item,
    "estimate_list": estimate_list,
    "estimate_get": estimate_get,
    "history_search": history_search,
}


def run_tool(session: Session, assistant_message_id: str, name: str, arguments: dict[str, Any]) -> ToolCall:
    call = ToolCall(
        message_id=assistant_message_id,
        name=name,
        arguments_json=json.dumps(arguments),
        status="running",
    )
    session.add(call)
    session.flush()
    try:
        if name not in TOOL_REGISTRY:
            raise ValueError(f"Unknown tool: {name}")
        result = TOOL_REGISTRY[name](session=session, tool_call_id=call.id, **arguments)
        call.result_json = json.dumps(result, default=str)
        call.status = "complete"
    except Exception as exc:
        call.status = "failed"
        call.error_text = str(exc)
    call.completed_at = utcnow()
    session.flush()
    return call
