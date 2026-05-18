import os

os.environ["SANDBOX_DB_PATH"] = "/tmp/hivemind-sandbox-test.sqlite"

import pytest
from fastapi.testclient import TestClient

from app.assistant import set_anthropic_client_factory
from app.db import Base, engine
from app.main import app
from app.seed import seed


@pytest.fixture(autouse=True)
def reset_database():
    set_anthropic_client_factory(None)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed()
    yield
    set_anthropic_client_factory(None)


@pytest.fixture
def client():
    return TestClient(app)


def login(client: TestClient, email: str):
    response = client.post("/auth/login", json={"email": email, "password": "x"})
    assert response.status_code == 200, response.text
    return response.json()["user"]
