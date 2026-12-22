import random
from dataclasses import replace
from datetime import datetime

from src.citrus import errors
from src.citrus.schemas import DailyResponse, Reward, RewardResponse
from src.citrus.services.clock import korean_date, seconds_to_tomorrow
from src.citrus.stores.base import CitrusStore, DailyRecord, User


def read_daily(store: CitrusStore, user: User, now: datetime) -> DailyResponse:
    return _describe(store.get_daily(user), _daily_spins(store), now)


# 오늘의 출석 보상을 준다. 무엇을 줄지는 서버의 보상표가 정한다
def claim_attendance(store: CitrusStore, user: User, request_id: str, now: datetime) -> RewardResponse:
    record = store.get_daily(user)
    repeated = _repeated(record, "attendance", request_id)
    if repeated:
        return repeated

    today = korean_date(now)
    if record.last_attendance_date == today:
        raise errors.already_claimed()

    rewards = store.get_table("attendance_rewards")
    index = record.attendance_count % len(rewards)
    changed = replace(record, attendance_count=record.attendance_count + 1, last_attendance_date=today)
    return _commit(store, user, record, changed, "attendance", request_id, index, rewards[index], now)


# 룰렛을 돌린다. 결과는 서버가 가중치대로 뽑고, 게임은 받은 칸에 멈추는 연출만 한다
def spin_roulette(
    store: CitrusStore, user: User, request_id: str, now: datetime, rng: random.Random
) -> RewardResponse:
    record = store.get_daily(user)
    repeated = _repeated(record, "roulette", request_id)
    if repeated:
        return repeated

    today = korean_date(now)
    used = record.roulette_used if record.roulette_date == today else 0
    if used >= _daily_spins(store):
        raise errors.no_spins()

    slots = store.get_table("roulette_slots")
    index = rng.choices(range(len(slots)), weights=[slot["weight"] for slot in slots])[0]
    changed = replace(record, roulette_date=today, roulette_used=used + 1)
    return _commit(store, user, record, changed, "roulette", request_id, index, slots[index], now)


def _commit(store, user, before, after, kind, request_id, index, row, now) -> RewardResponse:
    response = RewardResponse(
        reward=Reward(kind=row["kind"], amount=row["amount"], label=row["label"]),
        index=index,
        daily=_describe(after, _daily_spins(store), now),
    )

    # 결과까지 한 행에 함께 저장해, 응답이 사라져도 같은 요청에 같은 답을 줄 수 있다
    results = {**after.results, kind: {"request_id": request_id, "response": response.model_dump()}}
    if not store.put_daily(user, replace(after, results=results), before.revision, now):
        # 동시에 온 다른 요청이 먼저 처리됐다. 같은 요청의 재시도였으면 그 결과를 돌려준다
        repeated = _repeated(store.get_daily(user), kind, request_id)
        if repeated:
            return repeated
        raise errors.save_conflict()
    return response


def _repeated(record: DailyRecord, kind: str, request_id: str) -> RewardResponse | None:
    result = record.results.get(kind)
    if result and result["request_id"] == request_id:
        return RewardResponse.model_validate(result["response"])
    return None


def _describe(record: DailyRecord, daily_spins: int, now: datetime) -> DailyResponse:
    today = korean_date(now)
    used = record.roulette_used if record.roulette_date == today else 0
    return DailyResponse(
        today=today,
        attendance_count=record.attendance_count,
        can_claim_attendance=record.last_attendance_date != today,
        spins_left=max(0, daily_spins - used),
        seconds_to_tomorrow=seconds_to_tomorrow(now),
    )


def _daily_spins(store: CitrusStore) -> int:
    return next(int(row["value"]) for row in store.get_table("balance") if row["key"] == "roulette_daily_spins")
