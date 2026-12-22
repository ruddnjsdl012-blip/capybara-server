import threading
import time
from dataclasses import replace
from datetime import datetime

import httpx
from postgrest.exceptions import APIError
from supabase import ClientOptions, create_client
from supabase_auth.errors import AuthApiError, AuthError, AuthInvalidJwtError

from src.citrus import errors
from src.citrus.stores.base import DailyRecord, SaveRecord, Session, User
from src.citrus.stores.seed import TABLES

# 기획 값을 다시 읽기까지의 시간(초). Supabase에서 숫자를 고치면 늦어도 1분 뒤에는 반영된다
TABLE_CACHE_SECONDS = 60

# Postgres가 같은 키의 행이 이미 있을 때 돌려주는 코드
UNIQUE_VIOLATION = "23505"


# 가입할 때 Supabase가 주는 오류 코드와, 플레이어에게 알려 줄 오류
SIGN_UP_ERRORS = {
    "user_already_exists": errors.email_exists,
    "email_exists": errors.email_exists,
    "over_email_send_rate_limit": errors.too_many_signups,
    "over_request_rate_limit": errors.too_many_signups,
    "weak_password": errors.weak_password,
}


# Supabase Auth와 데이터베이스를 쓰는 실제 저장소
class SupabaseStore:
    name = "supabase"

    def __init__(self, url: str, publishable_key: str):
        self._url = url
        self._key = publishable_key
        self._cache: dict[str, tuple[float, list[dict]]] = {}
        self._lock = threading.Lock()

    def register(self, email: str, password: str) -> None:
        try:
            result = self._client().auth.sign_up({"email": email, "password": password})
        except (AuthError, httpx.HTTPError) as error:
            raise SIGN_UP_ERRORS.get(getattr(error, "code", None), errors.store_unavailable)() from error
        if result.user is not None and result.user.identities == []:
            # 메일 확인이 켜져 있으면 이미 있는 이메일에도 성공처럼 답하고 identities만 비워 둔다
            raise errors.email_exists()

    def login(self, email: str, password: str) -> Session:
        try:
            result = self._client().auth.sign_in_with_password({"email": email, "password": password})
        except AuthApiError as error:
            if error.code == "invalid_credentials":
                raise errors.invalid_credentials() from error
            if error.code == "email_not_confirmed":
                raise errors.email_not_confirmed() from error
            raise errors.store_unavailable() from error
        except (AuthError, httpx.HTTPError) as error:
            raise errors.store_unavailable() from error
        return self._to_session(result.session)

    def refresh(self, refresh_token: str) -> Session:
        try:
            result = self._client().auth.refresh_session(refresh_token)
        except AuthError as error:
            # 이미 썼거나 만료된 갱신 토큰이다
            raise errors.unauthorized() from error
        except httpx.HTTPError as error:
            raise errors.store_unavailable() from error
        if result.session is None:
            raise errors.unauthorized()
        return self._to_session(result.session)

    def get_user(self, access_token: str) -> User:
        try:
            result = self._client().auth.get_user(access_token)
        except (AuthApiError, AuthInvalidJwtError) as error:
            raise errors.unauthorized() from error
        except (AuthError, httpx.HTTPError) as error:
            raise errors.store_unavailable() from error
        if result is None:
            raise errors.unauthorized()
        return User(result.user.id, result.user.email or "", access_token)

    def get_table(self, table: str) -> list[dict]:
        with self._lock:
            cached = self._cache.get(table)
            if cached and time.monotonic() - cached[0] < TABLE_CACHE_SECONDS:
                return cached[1]
        query = self._client().table(f"citrus_{table}").select("*").order(TABLES[table])
        rows = self._execute(query)
        with self._lock:
            self._cache[table] = (time.monotonic(), rows)
        return rows

    def get_save(self, user: User) -> SaveRecord | None:
        query = (
            self._client(user).table("citrus_player_saves")
            .select("data,revision,updated_at")
            .eq("user_id", user.id)
        )
        rows = self._execute(query)
        if not rows:
            return None
        return SaveRecord(rows[0]["data"], rows[0]["revision"], datetime.fromisoformat(rows[0]["updated_at"]))

    def put_save(self, user: User, data: dict, expected_revision: int, now: datetime) -> bool:
        return self._put(user, "citrus_player_saves", {"data": data}, expected_revision, now)

    def get_daily(self, user: User) -> DailyRecord:
        query = (
            self._client(user).table("citrus_daily_states")
            .select("attendance_count,last_attendance_date,roulette_date,roulette_used,results,revision")
            .eq("user_id", user.id)
        )
        rows = self._execute(query)
        return replace(DailyRecord(), **rows[0]) if rows else DailyRecord()

    def put_daily(self, user: User, record: DailyRecord, expected_revision: int, now: datetime) -> bool:
        values = {
            "attendance_count": record.attendance_count,
            "last_attendance_date": record.last_attendance_date,
            "roulette_date": record.roulette_date,
            "roulette_used": record.roulette_used,
            "results": record.results,
        }
        return self._put(user, "citrus_daily_states", values, expected_revision, now)

    def _put(self, user: User, table: str, values: dict, expected_revision: int, now: datetime) -> bool:
        row = {**values, "revision": expected_revision + 1, "updated_at": now.isoformat()}
        target = self._client(user).table(table)
        if expected_revision == 0:
            # 첫 저장은 새 행을 넣는다. 그사이 다른 기기가 먼저 넣었으면 충돌이다
            try:
                target.insert({**row, "user_id": user.id}).execute()
                return True
            except APIError as error:
                if error.code == UNIQUE_VIOLATION:
                    return False
                raise errors.store_unavailable() from error
            except httpx.HTTPError as error:
                raise errors.store_unavailable() from error

        # revision이 그대로일 때만 고친다. 고친 행이 없으면 충돌이다
        query = target.update(row).eq("user_id", user.id).eq("revision", expected_revision)
        return len(self._execute(query)) == 1

    def _client(self, user: User | None = None):
        # 로그인 정보가 다른 요청에 섞이지 않게 요청마다 새로 만든다
        options = ClientOptions(persist_session=False, auto_refresh_token=False)
        client = create_client(self._url, self._key, options=options)
        if user is not None:
            # 플레이어의 토큰으로 접속해야 RLS가 자기 행만 열어 준다
            client.postgrest.auth(user.access_token)
        return client

    @staticmethod
    def _execute(query) -> list[dict]:
        try:
            return query.execute().data
        except (APIError, httpx.HTTPError) as error:
            raise errors.store_unavailable() from error

    @staticmethod
    def _to_session(session) -> Session:
        return Session(session.user.email or "", session.access_token, session.refresh_token, session.expires_in)
