from fastapi import APIRouter

from src.citrus.dependencies import (
    ClockDependency,
    RandomDependency,
    StoreDependency,
    UserDependency,
)
from src.citrus.schemas import DailyResponse, RewardRequest, RewardResponse
from src.citrus.services.daily import claim_attendance, read_daily, spin_roulette

router = APIRouter(prefix="/citrus/daily", tags=["daily"])


@router.get("", response_model=DailyResponse)
def get_daily(
    user: UserDependency,
    store: StoreDependency,
    clock: ClockDependency,
):
    return read_daily(store, user, clock.now())


@router.post("/attendance", response_model=RewardResponse)
def post_attendance(
    body: RewardRequest,
    user: UserDependency,
    store: StoreDependency,
    clock: ClockDependency,
):
    return claim_attendance(store, user, body.request_id, clock.now())


@router.post("/roulette", response_model=RewardResponse)
def post_roulette(
    body: RewardRequest,
    user: UserDependency,
    store: StoreDependency,
    clock: ClockDependency,
    rng: RandomDependency,
):
    return spin_roulette(store, user, body.request_id, clock.now(), rng)
