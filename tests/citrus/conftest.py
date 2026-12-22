import random
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from src.citrus.app import create_app
from src.citrus.config import CitrusSettings
from src.citrus.stores.local_store import LocalStore


class FakeClock:
    def __init__(self):
        # 한국 시간 2026-12-24 12:00
        self.current = datetime(2026, 12, 24, 3, 0, tzinfo=UTC)

    def now(self):
        return self.current

    def advance(self, **kwargs):
        self.current += timedelta(**kwargs)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path / "store.json")


@pytest.fixture
def client(store, clock):
    settings = CitrusSettings(_env_file=None, citrus_store="local")
    return TestClient(create_app(settings, store=store, clock=clock, rng=random.Random(7)))


@pytest.fixture
def session(client):
    response = client.post("/citrus/auth/register", json={"email": "farmer@example.com", "password": "secret12"})
    assert response.status_code == 200
    return response.json()


@pytest.fixture
def headers(session):
    return {"Authorization": f"Bearer {session['access_token']}"}
