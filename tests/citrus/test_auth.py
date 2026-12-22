import pytest

from src.citrus.errors import CitrusError
from src.citrus.stores.local_store import LocalStore


def test_register_returns_session(session):
    assert session["email"] == "farmer@example.com"
    assert session["access_token"] and session["refresh_token"]


def test_register_same_email_is_rejected(client, session):
    response = client.post("/citrus/auth/register", json={"email": "Farmer@example.com", "password": "secret12"})
    assert (response.status_code, response.json()["code"]) == (400, "email_exists")


def test_login_with_wrong_password_is_rejected(client, session):
    response = client.post("/citrus/auth/login", json={"email": "farmer@example.com", "password": "wrong123"})
    assert (response.status_code, response.json()["code"]) == (401, "invalid_credentials")


def test_unknown_email_gets_same_answer_as_wrong_password(client):
    response = client.post("/citrus/auth/login", json={"email": "nobody@example.com", "password": "secret12"})
    assert response.json()["code"] == "invalid_credentials"


def test_refresh_gives_new_token_and_can_be_used_once(client, session):
    first = client.post("/citrus/auth/refresh", json={"refresh_token": session["refresh_token"]})
    second = client.post("/citrus/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert first.status_code == 200 and first.json()["access_token"] != session["access_token"]
    assert (second.status_code, second.json()["code"]) == (401, "unauthorized")


def test_expired_token_is_rejected(tmp_path):
    store = LocalStore(tmp_path / "expired.json", token_seconds=-1)
    store.register("a@example.com", "secret12")
    token = store.login("a@example.com", "secret12").access_token
    with pytest.raises(CitrusError) as caught:
        store.get_user(token)
    assert caught.value.code == "unauthorized"


def test_account_survives_restart(tmp_path):
    LocalStore(tmp_path / "keep.json").register("a@example.com", "secret12")
    assert LocalStore(tmp_path / "keep.json").login("a@example.com", "secret12").email == "a@example.com"


def test_password_is_not_stored_as_is(tmp_path):
    LocalStore(tmp_path / "hash.json").register("a@example.com", "secret12")
    assert "secret12" not in (tmp_path / "hash.json").read_text(encoding="utf-8")


def test_wrong_request_does_not_echo_password(client):
    response = client.post("/citrus/auth/register", json={"email": "not-an-email", "password": "secret12"})
    assert response.json()["code"] == "invalid_request"
    assert "secret12" not in response.text
