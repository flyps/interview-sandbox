import os

import pytest

from conftest import login


@pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY") or os.getenv("RUN_LIVE_ANTHROPIC_TEST") != "1",
    reason="Set ANTHROPIC_API_KEY and RUN_LIVE_ANTHROPIC_TEST=1 to run the paid live Anthropic smoke test.",
)
def test_live_anthropic_stream(client):
    login(client, "alice@example.test")
    chat = client.post("/chats", json={"scope": "personal", "title": "Live Anthropic smoke"}).json()
    with client.stream(
        "POST",
        f"/chats/{chat['id']}/stream",
        json={
            "content": "Reply with one short sentence about project estimation.",
            "selected_model": "claude-4-6-sonnet",
        },
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert "event: chunk" in body
    messages = client.get(f"/chats/{chat['id']}/messages").json()
    assistant = messages[1]
    assert assistant["status"] == "complete"
    assert len(assistant["content"]) > 10
