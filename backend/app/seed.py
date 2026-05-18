from __future__ import annotations

from sqlalchemy import select

from .auth import get_or_create_user
from .db import Chat, Estimate, EstimateLineItem, Project, ProjectMember, init_db, is_seeded, session_scope
from .estimate_tools import recompute_estimate_totals

SEED_ESTIMATES = [
    (
        "Voice Chatbot MVP",
        "Conversational AI",
        "Polish voicebot with KB search and escalation.",
        18,
        29,
        "voice,llm,support",
    ),
    (
        "Support Ticket Triage Assistant",
        "Customer Support",
        "Classify, summarize, and route incoming support tickets.",
        12,
        20,
        "tickets,llm,workflow",
    ),
    (
        "Invoice Intake Automation",
        "Finance",
        "Extract invoice fields and queue human review.",
        14,
        24,
        "ocr,finance,automation",
    ),
    (
        "Candidate Screening Assistant",
        "HR",
        "Summarize candidate profiles and suggest interview questions.",
        9,
        15,
        "recruitment,llm",
    ),
    (
        "Fleet Maintenance Dashboard",
        "Logistics",
        "Operational dashboard with anomaly alerts.",
        20,
        34,
        "dashboard,analytics",
    ),
    (
        "Knowledge Hub Search",
        "Internal Tools",
        "Semantic search over sanitized policy documents.",
        10,
        18,
        "search,rag",
    ),
    (
        "Retail Shift Planner",
        "Retail",
        "Forecast staffing needs and propose shift coverage.",
        22,
        36,
        "planning,forecast",
    ),
    ("Medical Intake Form Assistant", "Healthcare", "Summarize fictional patient intake forms.", 16, 27, "forms,llm"),
    ("Contract Clause Review", "Legal", "Highlight risky clauses in fictional contracts.", 13, 21, "legal,review"),
    ("IoT Alert Explainer", "Manufacturing", "Explain sensor alerts and suggest next checks.", 11, 19, "iot,alerts"),
]


def add_member(session, project: Project, user_id: str, role: str) -> None:
    session.add(ProjectMember(project_id=project.id, user_id=user_id, role=role))


def seed() -> None:
    init_db()
    with session_scope() as session:
        if is_seeded(session):
            return
        alice = get_or_create_user(session, "alice@example.test")
        bob = get_or_create_user(session, "bob@example.test")
        carol = get_or_create_user(session, "carol@example.test")
        session.flush()

        project = Project(
            name="Recruitment Sandbox",
            description="Shared fictional project used to test membership and chat visibility.",
            owner_user_id=alice.id,
        )
        session.add(project)
        session.flush()
        add_member(session, project, alice.id, "owner")
        add_member(session, project, bob.id, "member")

        personal_chats = [
            Chat(title="Alice personal estimate", scope="personal", owner_user_id=alice.id),
            Chat(title="Discovery questions", scope="personal", owner_user_id=alice.id),
        ]
        project_chats = [
            Chat(title="Shared chatbot estimate", scope="project", project_id=project.id),
            Chat(title="Integration risk review", scope="project", project_id=project.id),
        ]
        session.add_all(personal_chats + project_chats)

        for title, industry, description, min_md, max_md, tags in SEED_ESTIMATES:
            estimate = Estimate(
                source="seeded",
                title=title,
                industry=industry,
                short_description=description,
                tags=tags,
                notes="Fictional sanitized example for recruitment exercises.",
            )
            session.add(estimate)
            session.flush()
            session.add(
                EstimateLineItem(
                    estimate_id=estimate.id,
                    role="Discovery + Delivery",
                    min_person_days=min_md,
                    max_person_days=max_md,
                    rationale="Seeded benchmark range.",
                )
            )
            session.flush()
            recompute_estimate_totals(session, estimate)

        assert session.scalar(select(ProjectMember).where(ProjectMember.user_id == carol.id)) is None


if __name__ == "__main__":
    seed()
