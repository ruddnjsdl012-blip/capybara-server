def test_health(client):
    assert client.get("/citrus/health").json() == {"status": "ok", "store": "local"}


def test_specs_are_sorted_and_linked(client):
    specs = client.get("/citrus/specs").json()
    ids = [row["id"] for row in specs["buildings"]]
    assert len(ids) == 8 and ids[0] == "duck" and ids[-1] == "worldtree"
    targets = {row["target_id"] for row in specs["researches"] + specs["achievements"] if row["target_id"]}
    assert targets <= set(ids)
    assert len(specs["attendance_rewards"]) == 7
    assert specs["balance"]["click_base"] == 1


def test_costs_grow_with_order(client):
    buildings = client.get("/citrus/specs").json()["buildings"]
    assert [b["base_cost"] for b in buildings] == sorted(b["base_cost"] for b in buildings)


def test_notices_come_newest_first(client):
    assert [row["id"] for row in client.get("/citrus/notices").json()["notices"]] == [3, 2, 1]


def test_other_site_can_call_server(client):
    response = client.options("/citrus/player", headers={
        "Origin": "https://html-classic.itch.zone",
        "Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
