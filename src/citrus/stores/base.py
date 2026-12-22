from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Session:
    email: str
    access_token: str
    refresh_token: str
    expires_in: int


@dataclass(frozen=True)
class User:
    id: str
    email: str
    # 데이터베이스가 행 주인을 확인하도록 요청에 그대로 실어 보내는 토큰
    access_token: str


@dataclass(frozen=True)
class SaveRecord:
    data: dict
    revision: int
    updated_at: datetime


# 하루 단위 보상의 상태. results에는 마지막 요청의 결과를 담아 재시도에 같은 답을 준다
@dataclass(frozen=True)
class DailyRecord:
    attendance_count: int = 0
    last_attendance_date: str = ""
    roulette_date: str = ""
    roulette_used: int = 0
    results: dict = field(default_factory=dict)
    revision: int = 0


# 서버가 데이터를 읽고 쓰는 약속. Supabase와 로컬 파일이 같은 약속을 지킨다
class CitrusStore(Protocol):
    name: str

    def register(self, email: str, password: str) -> None: ...

    def login(self, email: str, password: str) -> Session: ...

    def refresh(self, refresh_token: str) -> Session: ...

    def get_user(self, access_token: str) -> User: ...

    def get_table(self, table: str) -> list[dict]: ...

    def get_save(self, user: User) -> SaveRecord | None: ...

    # expected_revision과 저장된 revision이 다르면 False를 돌려준다
    def put_save(self, user: User, data: dict, expected_revision: int, now: datetime) -> bool: ...

    def get_daily(self, user: User) -> DailyRecord: ...

    def put_daily(self, user: User, record: DailyRecord, expected_revision: int, now: datetime) -> bool: ...
