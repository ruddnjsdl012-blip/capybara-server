import collections
import random

from src.citrus.services.daily import spin_roulette


def claim(client, headers, request_id):
    return client.post("/citrus/daily/attendance", headers=headers, json={"request_id": request_id})


def spin(client, headers, request_id):
    return client.post("/citrus/daily/roulette", headers=headers, json={"request_id": request_id})


def test_first_claim_gives_day_one(client, headers):
    body = claim(client, headers, "request-1").json()
    assert body["reward"]["label"] == "귤 3분치" and body["index"] == 0
    assert body["daily"]["attendance_count"] == 1 and not body["daily"]["can_claim_attendance"]


def test_second_claim_on_same_day_is_rejected(client, headers):
    claim(client, headers, "request-1")
    response = claim(client, headers, "request-2")
    assert (response.status_code, response.json()["code"]) == (409, "already_claimed")


def test_retry_with_same_request_id_gives_same_reward_once(client, headers):
    first, second = claim(client, headers, "request-1"), claim(client, headers, "request-1")
    assert first.json() == second.json()
    assert client.get("/citrus/daily", headers=headers).json()["attendance_count"] == 1


def test_day_changes_at_korean_midnight(client, headers, clock):
    claim(client, headers, "request-1")
    # 한국 시간 23:59에는 아직 같은 날이다
    clock.advance(hours=11, minutes=59)
    assert claim(client, headers, "request-2").status_code == 409
    clock.advance(minutes=1)
    assert claim(client, headers, "request-3").json()["index"] == 1


def test_eighth_day_starts_again_from_day_one(client, headers, clock):
    indexes = []
    for day in range(8):
        indexes.append(claim(client, headers, f"request-{day}").json()["index"])
        clock.advance(days=1)
    assert indexes == [0, 1, 2, 3, 4, 5, 6, 0]


def test_roulette_can_be_spun_three_times_a_day(client, headers, clock):
    left = [spin(client, headers, f"request-{i}").json()["daily"]["spins_left"] for i in range(3)]
    assert left == [2, 1, 0]
    assert spin(client, headers, "request-9").json()["code"] == "no_spins"
    clock.advance(days=1)
    assert spin(client, headers, "request-10").status_code == 200


def test_roulette_retry_does_not_use_another_spin(client, headers):
    first, second = spin(client, headers, "request-1"), spin(client, headers, "request-1")
    assert first.json() == second.json()
    assert client.get("/citrus/daily", headers=headers).json()["spins_left"] == 2


# 연습용 저장소를 메모리에만 두고 많이 돌려 실제 확률이 가중치와 비슷한지 본다
def test_roulette_follows_weights(store, clock):
    from src.citrus.stores.base import DailyRecord, User

    class Endless:
        name = "endless"

        def get_table(self, table):
            return store.get_table(table)

        def get_daily(self, user):
            return DailyRecord()

        def put_daily(self, *args):
            return True

    rng, counts = random.Random(1), collections.Counter()
    for i in range(5000):
        counts[spin_roulette(Endless(), User("u", "e", "t"), f"request-{i}", clock.now(), rng).index] += 1
    weights = [slot["weight"] for slot in store.get_table("roulette_slots")]
    for index, weight in enumerate(weights):
        assert abs(counts[index] / 5000 - weight / sum(weights)) < 0.025
