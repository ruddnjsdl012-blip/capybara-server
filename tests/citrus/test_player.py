import json

import pytest


def put(client, headers, revision, **save):
    return client.put("/citrus/player", headers=headers, json={"revision": revision, "save": save})


def test_player_needs_login(client):
    assert client.get("/citrus/player").status_code == 401
    assert client.get("/citrus/player", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_new_player_has_no_save(client, headers):
    body = client.get("/citrus/player", headers=headers).json()
    assert body["save"] is None and body["revision"] == 0 and body["offline_seconds"] == 0


def test_saved_data_comes_back(client, headers):
    assert put(client, headers, 0, tangerines=12.5, lifetime_earned=100, buildings={"duck": 3}).json()["revision"] == 1
    body = client.get("/citrus/player", headers=headers).json()
    assert body["save"]["tangerines"] == 12.5 and body["save"]["buildings"] == {"duck": 3}
    assert body["revision"] == 1


def test_offline_time_is_measured_by_server(client, headers, clock):
    put(client, headers, 0, tangerines=1)
    clock.advance(hours=2)
    assert client.get("/citrus/player", headers=headers).json()["offline_seconds"] == 7200


def test_old_revision_does_not_overwrite(client, headers):
    put(client, headers, 0, tangerines=1)
    put(client, headers, 1, tangerines=2)
    response = put(client, headers, 1, tangerines=999)
    assert (response.status_code, response.json()["code"]) == (409, "save_conflict")
    assert client.get("/citrus/player", headers=headers).json()["save"]["tangerines"] == 2


def test_lifetime_earned_cannot_go_down(client, headers):
    put(client, headers, 0, lifetime_earned=500)
    response = put(client, headers, 1, lifetime_earned=100)
    assert (response.status_code, response.json()["code"]) == (422, "invalid_save")


@pytest.mark.parametrize("save", [
    {"tangerines": -1},
    {"seeds": -3},
    {"buildings": {"duck": -1}},
    {"version": 2},
])
def test_broken_save_is_rejected(client, headers, save):
    assert put(client, headers, 0, **save).status_code == 422


def test_infinite_number_is_rejected(client, headers):
    body = json.dumps({"revision": 0, "save": {"tangerines": float("inf")}})
    response = client.put(
        "/citrus/player", headers={**headers, "Content-Type": "application/json"}, content=body
    )
    assert response.status_code == 422


def test_players_do_not_see_each_other(client, headers):
    put(client, headers, 0, tangerines=77)
    other = client.post("/citrus/auth/register", json={"email": "b@example.com", "password": "secret12"}).json()
    body = client.get("/citrus/player", headers={"Authorization": f"Bearer {other['access_token']}"}).json()
    assert body["save"] is None
