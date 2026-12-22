import json
from pathlib import Path

DATA_DIRECTORY = Path(__file__).resolve().parent.parent / "data"

# 테이블 이름과 정렬 기준. SQL과 두 저장소가 같은 목록을 쓴다
TABLES = {
    "buildings": "sort_order",
    "researches": "sort_order",
    "achievements": "sort_order",
    "attendance_rewards": "day",
    "roulette_slots": "slot_index",
    "notices": "id",
    "balance": "key",
}


# 기획 값 파일 하나를 행 목록으로 읽는다. balance는 {키: 값}을 행으로 바꾼다
def load_seed(table: str) -> list[dict]:
    rows = json.loads((DATA_DIRECTORY / f"{table}.json").read_text(encoding="utf-8"))
    if isinstance(rows, dict):
        return [{"key": key, "value": value} for key, value in rows.items()]
    return rows
