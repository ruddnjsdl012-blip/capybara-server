import math
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


# 가입과 로그인 요청이 같이 쓰는 본문
class AccountRequest(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=72)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=4096)


class SessionResponse(BaseModel):
    email: str
    access_token: str
    refresh_token: str
    expires_in: int


# 한 계정의 농장 진행 데이터. 게임이 보낸 값이 말이 되는지 여기서 먼저 거른다
class FarmSave(BaseModel):
    version: int = Field(default=1, ge=1, le=1)
    tangerines: float = Field(default=0, ge=0)
    run_earned: float = Field(default=0, ge=0)
    lifetime_earned: float = Field(default=0, ge=0)
    seeds: int = Field(default=0, ge=0)
    buildings: dict[str, int] = Field(default_factory=dict)
    researches: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    chapter: int = Field(default=0, ge=0, le=20)
    cold_clicks_left: int = Field(default=0, ge=0, le=10000)
    cold_cleared: bool = False
    clicks: int = Field(default=0, ge=0)
    yuzu_caught: int = Field(default=0, ge=0)
    rebirth_count: int = Field(default=0, ge=0)
    ending_count: int = Field(default=0, ge=0)
    run_seconds: float = Field(default=0, ge=0)
    best_run_seconds: float = Field(default=0, ge=0)

    @field_validator("tangerines", "run_earned", "lifetime_earned", "run_seconds", "best_run_seconds")
    @classmethod
    def must_be_finite(cls, value: float) -> float:
        # 무한대와 NaN은 JSON으로 저장할 수 없다
        if not math.isfinite(value):
            raise ValueError("유한한 숫자여야 합니다.")
        return value

    @field_validator("buildings")
    @classmethod
    def counts_in_range(cls, value: dict[str, int]) -> dict[str, int]:
        if any(count < 0 or count > 100000 for count in value.values()):
            raise ValueError("건물 수가 범위를 벗어났습니다.")
        return value


# 저장 요청. 게임이 마지막으로 본 revision을 함께 보내 옛 데이터가 새 데이터를 덮지 못하게 한다
class SaveRequest(BaseModel):
    revision: int = Field(ge=0)
    save: FarmSave


class SaveResponse(BaseModel):
    revision: int
    server_time: datetime


class PlayerResponse(BaseModel):
    save: FarmSave | None
    revision: int
    offline_seconds: float
    server_time: datetime


# 보상 요청. 같은 request_id로 다시 보내면 처음과 같은 결과를 돌려준다
class RewardRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)


class DailyResponse(BaseModel):
    today: str
    attendance_count: int
    can_claim_attendance: bool
    spins_left: int
    seconds_to_tomorrow: int


class Reward(BaseModel):
    kind: str
    amount: float
    label: str


class RewardResponse(BaseModel):
    reward: Reward
    index: int
    daily: DailyResponse
