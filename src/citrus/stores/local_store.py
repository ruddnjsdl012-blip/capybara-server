import hashlib
import json
import os
import secrets
import threading
import time
import uuid
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from src.citrus import errors
from src.citrus.stores.base import DailyRecord, SaveRecord, Session, User
from src.citrus.stores.seed import TABLES, load_seed


# 개발과 테스트에 쓰는 저장소. JSON 파일 하나에 모든 계정을 담는다
class LocalStore:
    name = "local"

    def __init__(self, path: Path, token_seconds: int = 3600):
        self._path = path
        self._token_seconds = token_seconds
        # 요청은 여러 스레드에서 오므로 읽고 쓰는 동안 잠근다
        self._lock = threading.RLock()
        self._state = {"users": {}, "saves": {}, "daily": {}, "access": {}, "refresh": {}}
        if path.exists():
            self._state.update(json.loads(path.read_text(encoding="utf-8")))

    def register(self, email: str, password: str) -> None:
        email = email.lower()
        with self._lock:
            if email in self._state["users"]:
                raise errors.email_exists()
            salt = secrets.token_hex(16)
            self._state["users"][email] = {
                "id": str(uuid.uuid4()),
                "salt": salt,
                "password": self._hash(password, salt),
            }
            self._write()

    def login(self, email: str, password: str) -> Session:
        email = email.lower()
        with self._lock:
            user = self._state["users"].get(email)
            if user is None or not secrets.compare_digest(user["password"], self._hash(password, user["salt"])):
                raise errors.invalid_credentials()
            return self._issue(email)

    def refresh(self, refresh_token: str) -> Session:
        with self._lock:
            # 갱신 토큰은 한 번만 쓸 수 있다
            email = self._state["refresh"].pop(refresh_token, None)
            if email is None:
                raise errors.unauthorized()
            return self._issue(email)

    def get_user(self, access_token: str) -> User:
        with self._lock:
            entry = self._state["access"].get(access_token)
            if entry is None or entry["expires_at"] < time.time():
                raise errors.unauthorized()
            return User(self._state["users"][entry["email"]]["id"], entry["email"], access_token)

    def get_table(self, table: str) -> list[dict]:
        return sorted(load_seed(table), key=lambda row: row[TABLES[table]])

    def get_save(self, user: User) -> SaveRecord | None:
        with self._lock:
            row = self._state["saves"].get(user.id)
            if row is None:
                return None
            return SaveRecord(row["data"], row["revision"], datetime.fromisoformat(row["updated_at"]))

    def put_save(self, user: User, data: dict, expected_revision: int, now: datetime) -> bool:
        with self._lock:
            row = self._state["saves"].get(user.id)
            if (row["revision"] if row else 0) != expected_revision:
                return False
            self._state["saves"][user.id] = {
                "data": data,
                "revision": expected_revision + 1,
                "updated_at": now.isoformat(),
            }
            self._write()
            return True

    def get_daily(self, user: User) -> DailyRecord:
        with self._lock:
            row = self._state["daily"].get(user.id)
            return DailyRecord(**row) if row else DailyRecord()

    def put_daily(self, user: User, record: DailyRecord, expected_revision: int, now: datetime) -> bool:
        with self._lock:
            row = self._state["daily"].get(user.id)
            if (row["revision"] if row else 0) != expected_revision:
                return False
            self._state["daily"][user.id] = {**asdict(record), "revision": expected_revision + 1}
            self._write()
            return True

    def _issue(self, email: str) -> Session:
        # 만료된 토큰을 치우고 새 토큰 한 쌍을 만든다
        now = time.time()
        self._state["access"] = {
            token: entry for token, entry in self._state["access"].items() if entry["expires_at"] >= now
        }
        access_token, refresh_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self._state["access"][access_token] = {"email": email, "expires_at": now + self._token_seconds}
        self._state["refresh"][refresh_token] = email
        self._write()
        return Session(email, access_token, refresh_token, self._token_seconds)

    def _write(self) -> None:
        # 쓰다가 꺼져도 파일이 깨지지 않게 임시 파일에 쓴 뒤 바꿔 끼운다
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._state, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self._path)

    @staticmethod
    def _hash(password: str, salt: str) -> str:
        return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
