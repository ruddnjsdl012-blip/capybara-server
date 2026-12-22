from datetime import datetime

from src.citrus import errors
from src.citrus.schemas import FarmSave, PlayerResponse, SaveResponse
from src.citrus.stores.base import CitrusStore, User


# 진행 데이터를 읽는다. 자리를 비운 시간은 서버 시계로 재서 알려 준다
def load_player(store: CitrusStore, user: User, now: datetime) -> PlayerResponse:
    record = store.get_save(user)
    if record is None:
        return PlayerResponse(save=None, revision=0, offline_seconds=0, server_time=now)

    offline_seconds = max(0.0, (now - record.updated_at).total_seconds())
    return PlayerResponse(
        save=FarmSave.model_validate(record.data),
        revision=record.revision,
        offline_seconds=offline_seconds,
        server_time=now,
    )


# 진행 데이터를 저장한다. 게임이 본 revision이 최신일 때만 받아들인다
def save_player(store: CitrusStore, user: User, save: FarmSave, revision: int, now: datetime) -> SaveResponse:
    previous = store.get_save(user)
    if (previous.revision if previous else 0) != revision:
        raise errors.save_conflict()

    # 줄어들 수 없는 값이 줄었으면 잘못된 데이터다
    if previous is not None:
        old = FarmSave.model_validate(previous.data)
        if save.lifetime_earned < old.lifetime_earned * (1 - 1e-9):
            raise errors.invalid_save("모두 모은 귤이 줄어들 수 없습니다.")
        if save.rebirth_count < old.rebirth_count or save.ending_count < old.ending_count:
            raise errors.invalid_save("환생과 엔딩 횟수가 줄어들 수 없습니다.")

    # 확인하는 사이에 다른 요청이 저장했을 수 있으므로 저장소가 한 번 더 비교한다
    if not store.put_save(user, save.model_dump(), revision, now):
        raise errors.save_conflict()

    return SaveResponse(revision=revision + 1, server_time=now)
