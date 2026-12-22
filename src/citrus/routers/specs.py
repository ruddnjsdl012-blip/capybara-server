from fastapi import APIRouter

from src.citrus.dependencies import StoreDependency

router = APIRouter(prefix="/citrus", tags=["specs"])


# 게임이 쓰는 기획 값을 한 번에 돌려준다. 빌드를 다시 하지 않고 밸런스를 바꿀 수 있다
@router.get("/specs")
def specs(store: StoreDependency):
    return {
        "buildings": store.get_table("buildings"),
        "researches": store.get_table("researches"),
        "achievements": store.get_table("achievements"),
        "attendance_rewards": store.get_table("attendance_rewards"),
        "roulette_slots": store.get_table("roulette_slots"),
        "balance": {row["key"]: row["value"] for row in store.get_table("balance")},
    }


# 공지를 새것부터 돌려준다
@router.get("/notices")
def notices(store: StoreDependency):
    return {"notices": list(reversed(store.get_table("notices")))}
