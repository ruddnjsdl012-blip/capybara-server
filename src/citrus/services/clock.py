from datetime import UTC, datetime, timedelta, timezone

# 날짜는 한국 시간 자정에 바뀐다. 플레이어 기기의 시계는 믿지 않는다
KOREA = timezone(timedelta(hours=9))


# 지금 시각을 알려 준다. 테스트에서는 다른 시계로 바꿔 끼운다
class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def korean_date(now: datetime) -> str:
    return now.astimezone(KOREA).date().isoformat()


def seconds_to_tomorrow(now: datetime) -> int:
    local = now.astimezone(KOREA)
    tomorrow = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((tomorrow - local).total_seconds())
