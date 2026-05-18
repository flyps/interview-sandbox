import json

from conftest import login
from sqlalchemy import select

from app.assistant import set_anthropic_client_factory
from app.db import Chat, Estimate, EstimateLineItem, Message, ToolCall, session_scope
from app.estimate_tools import history_search, recompute_estimate_totals


class FakeAnthropicStream:
    def __init__(self, chunks):
        self.text_stream = iter(chunks)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, exc_tb):
        return None


class FakeMessages:
    def __init__(self):
        self.calls = []

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        return FakeAnthropicStream(["Live ", "Anthropic ", "response"])


class FakeAnthropicClient:
    def __init__(self):
        self.messages = FakeMessages()


def test_login_creates_or_loads_user(client):
    user = login(client, "new.person@example.test")
    assert user["email"] == "new.person@example.test"
    loaded = client.get("/auth/me").json()["user"]
    assert loaded["id"] == user["id"]


def test_personal_chat_cannot_be_read_by_another_user(client):
    alice_client = client
    login(alice_client, "alice@example.test")
    chat = alice_client.post("/chats", json={"scope": "personal", "title": "Private"}).json()

    from fastapi.testclient import TestClient

    from app.main import app

    bob_client = TestClient(app)
    login(bob_client, "bob@example.test")
    response = bob_client.get(f"/chats/{chat['id']}")
    assert response.status_code == 403


def test_project_visibility_rules(client):
    from fastapi.testclient import TestClient

    from app.main import app

    alice_client = client
    login(alice_client, "alice@example.test")
    project = alice_client.post("/projects", json={"name": "Shared", "description": "Test"}).json()
    chat = alice_client.post(
        "/chats",
        json={"scope": "project", "project_id": project["id"], "title": "Shared chat"},
    ).json()
    alice_client.post(f"/projects/{project['id']}/members", json={"email": "bob@example.test"})

    bob_client = TestClient(app)
    login(bob_client, "bob@example.test")
    assert bob_client.get(f"/chats/{chat['id']}").status_code == 200

    carol_client = TestClient(app)
    login(carol_client, "carol@example.test")
    assert carol_client.get(f"/chats/{chat['id']}").status_code == 403


def test_model_selection_persists(client):
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Model test"}).json()
    message = client.post(
        f"/chats/{chat['id']}/messages",
        json={"content": "Hello", "selected_model": "mock-fast"},
    ).json()
    assert message["selected_model"] == "mock-fast"


def test_estimate_total_recomputation():
    with session_scope() as session:
        estimate = Estimate(title="Totals", source="tool_created")
        session.add(estimate)
        session.flush()
        session.add_all(
            [
                EstimateLineItem(estimate_id=estimate.id, role="A", min_person_days=1, max_person_days=2),
                EstimateLineItem(estimate_id=estimate.id, role="B", min_person_days=3, max_person_days=5),
            ]
        )
        session.flush()
        recompute_estimate_totals(session, estimate)
        assert estimate.effort_min_md == 4
        assert estimate.effort_max_md == 7


def test_history_search_ranks_relevant_seed(client):
    login(client, "alice@example.test")
    with session_scope() as session:
        result = history_search(session, query="support ticket triage")
    assert result["matches"][0]["title"] == "Support Ticket Triage Assistant"


def test_stream_persists_user_assistant_and_tools(client):
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Stream test"}).json()
    with client.stream(
        "POST",
        f"/chats/{chat['id']}/stream",
        json={"content": "Create an estimate for a support ticket triage assistant", "selected_model": "mock-fast"},
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "event: tool_call" in body
    messages = client.get(f"/chats/{chat['id']}/messages").json()
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[0]["selected_model"] == "mock-fast"
    assert messages[1]["status"] == "complete"
    assert len(messages[1]["tool_calls"]) >= 2
    first_message_event = next(
        line.removeprefix("data: ") for line in body.splitlines() if line.startswith("data: ") and '"message"' in line
    )
    assert "T" in json.loads(first_message_event)["message"]["created_at"]


def test_delete_chat_removes_messages_tools_and_estimates(client):
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Delete test"}).json()
    with client.stream(
        "POST",
        f"/chats/{chat['id']}/stream",
        json={"content": "Create an estimate for a support ticket triage assistant", "selected_model": "mock-fast"},
    ) as response:
        assert response.status_code == 200
        _ = "".join(response.iter_text())
    persisted_messages = client.get(f"/chats/{chat['id']}/messages").json()
    tool_call_ids = [call["id"] for message in persisted_messages for call in message["tool_calls"]]
    with session_scope() as session:
        estimate_ids = [
            estimate.id for estimate in session.scalars(select(Estimate).where(Estimate.chat_id == chat["id"])).all()
        ]

    assert client.delete(f"/chats/{chat['id']}").status_code == 200
    assert client.get(f"/chats/{chat['id']}").status_code == 404

    with session_scope() as session:
        assert session.get(Chat, chat["id"]) is None
        assert session.scalars(select(Message).where(Message.chat_id == chat["id"])).all() == []
        assert session.scalars(select(Estimate).where(Estimate.chat_id == chat["id"])).all() == []
        assert (
            session.scalars(select(EstimateLineItem).where(EstimateLineItem.estimate_id.in_(estimate_ids))).all() == []
        )
        for tool_call_id in tool_call_ids:
            assert session.get(ToolCall, tool_call_id) is None


def test_failed_tool_call_is_returned(client):
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Failure test"}).json()
    with client.stream(
        "POST",
        f"/chats/{chat['id']}/stream",
        json={"content": "please fail tool", "selected_model": "mock-fast"},
    ) as response:
        assert response.status_code == 200
        _ = "".join(response.iter_text())
    assistant = client.get(f"/chats/{chat['id']}/messages").json()[1]
    assert assistant["tool_calls"][0]["status"] == "failed"
    assert "Estimate not found" in assistant["tool_calls"][0]["error_text"]


def test_langgraph_smoke_endpoint(client):
    login(client, "alice@example.test")
    result = client.get("/dev/langgraph-smoke").json()
    assert result["graph"] == "ok"
    assert "generate_anthropic_response" in result["chat_graph_nodes"]


def test_anthropic_model_requires_api_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Real model"}).json()
    with client.stream(
        "POST",
        f"/chats/{chat['id']}/stream",
        json={"content": "hello", "selected_model": "claude-4-6-sonnet"},
    ) as response:
        assert response.status_code == 200
        _ = "".join(response.iter_text())
    assistant = client.get(f"/chats/{chat['id']}/messages").json()[1]
    assert assistant["status"] == "failed"
    assert "ANTHROPIC_API_KEY is not set" in assistant["error_text"]


def test_anthropic_model_streams_through_langgraph(client, monkeypatch):
    fake_client = FakeAnthropicClient()
    set_anthropic_client_factory(lambda: fake_client)
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-test-model")
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Live model"}).json()
    with client.stream(
        "POST",
        f"/chats/{chat['id']}/stream",
        json={"content": "Use the live model for this estimate", "selected_model": "claude-4-6-sonnet"},
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert "event: tool_call" in body
    assert "Live Anthropic response" in body
    assistant = client.get(f"/chats/{chat['id']}/messages").json()[1]
    assert assistant["status"] == "complete"
    assert assistant["content"] == "Live Anthropic response"
    assert assistant["tool_calls"][0]["name"] == "history_search"
    assert fake_client.messages.calls[0]["model"] == "claude-test-model"
