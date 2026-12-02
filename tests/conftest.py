import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def user_id() -> str:
    return f"user-{uuid.uuid4()}"


@pytest.fixture
def topup(client, user_id):
    def make(amount: int, payment_id: str | None = None):
        return client.post(
            "/topup",
            json={
                "user_id": user_id,
                "payment_id": payment_id or f"pay-{uuid.uuid4()}",
                "amount": amount,
            },
        )

    return make


@pytest.fixture
def generate(client, user_id):
    return lambda: client.post("/generations", json={"user_id": user_id})


@pytest.fixture
def complete(client):
    return lambda generation_id, ok: client.post(
        f"/generations/{generation_id}/complete", json={"ok": ok}
    )


@pytest.fixture
def get_balance(client, user_id):
    return lambda: client.get("/balance", params={"user_id": user_id}).json()
