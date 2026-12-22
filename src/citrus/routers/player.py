from fastapi import APIRouter

from src.citrus.dependencies import ClockDependency, StoreDependency, UserDependency
from src.citrus.schemas import PlayerResponse, SaveRequest, SaveResponse
from src.citrus.services.player import load_player, save_player

router = APIRouter(prefix="/citrus/player", tags=["player"])


@router.get("", response_model=PlayerResponse)
def get_player(
    user: UserDependency,
    store: StoreDependency,
    clock: ClockDependency,
):
    return load_player(store, user, clock.now())


@router.put("", response_model=SaveResponse)
def put_player(
    body: SaveRequest,
    user: UserDependency,
    store: StoreDependency,
    clock: ClockDependency,
):
    return save_player(store, user, body.save, body.revision, clock.now())
