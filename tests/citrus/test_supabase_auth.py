from types import SimpleNamespace

import pytest
from supabase_auth.errors import AuthApiError

from src.citrus.errors import CitrusError
from src.citrus.stores.supabase_store import SupabaseStore


# Supabase에 접속하지 않고, 정해 둔 답이나 오류를 돌려주는 가짜 인증
class FakeAuth:
    def __init__(self, sign_up=None, sign_in=None):
        self._sign_up = sign_up
        self._sign_in = sign_in

    def sign_up(self, credentials):
        return self._answer(self._sign_up)

    def sign_in_with_password(self, credentials):
        return self._answer(self._sign_in)

    @staticmethod
    def _answer(answer):
        if isinstance(answer, Exception):
            raise answer
        return answer


def make_store(monkeypatch, **answers):
    store = SupabaseStore("https://example.supabase.co", "key")
    monkeypatch.setattr(store, "_client", lambda *args: SimpleNamespace(auth=FakeAuth(**answers)))
    return store


def test_login_before_confirming_email_tells_to_check_mail(monkeypatch):
    store = make_store(monkeypatch, sign_in=AuthApiError("Email not confirmed", 400, "email_not_confirmed"))
    with pytest.raises(CitrusError) as caught:
        store.login("farmer@example.com", "secret12")
    assert (caught.value.status_code, caught.value.code) == (403, "email_not_confirmed")


@pytest.mark.parametrize(
    ("supabase_code", "status_code", "code"),
    [
        ("user_already_exists", 400, "email_exists"),
        ("over_email_send_rate_limit", 429, "too_many_signups"),
        ("weak_password", 400, "weak_password"),
        ("unexpected_failure", 503, "store_unavailable"),
    ],
)
def test_register_explains_why_it_failed(monkeypatch, supabase_code, status_code, code):
    store = make_store(monkeypatch, sign_up=AuthApiError("failed", 400, supabase_code))
    with pytest.raises(CitrusError) as caught:
        store.register("farmer@example.com", "secret12")
    assert (caught.value.status_code, caught.value.code) == (status_code, code)


def test_register_finds_existing_email_hidden_by_supabase(monkeypatch):
    # 메일 확인이 켜져 있으면 Supabase는 이미 있는 이메일에도 성공처럼 답하고 identities만 비워 둔다
    hidden = SimpleNamespace(user=SimpleNamespace(identities=[]), session=None)
    store = make_store(monkeypatch, sign_up=hidden)
    with pytest.raises(CitrusError) as caught:
        store.register("farmer@example.com", "secret12")
    assert caught.value.code == "email_exists"


def test_register_accepts_new_email(monkeypatch):
    created = SimpleNamespace(user=SimpleNamespace(identities=[SimpleNamespace(provider="email")]), session=None)
    make_store(monkeypatch, sign_up=created).register("farmer@example.com", "secret12")
