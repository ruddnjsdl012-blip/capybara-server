from dataclasses import asdict

from fastapi import APIRouter

from src.citrus.dependencies import StoreDependency
from src.citrus.schemas import AccountRequest, RefreshRequest, SessionResponse

router = APIRouter(prefix="/citrus/auth", tags=["auth"])


# 가입하고 바로 로그인한 토큰을 돌려준다
@router.post("/register", response_model=SessionResponse)
def register(body: AccountRequest, store: StoreDependency):
    store.register(body.email, body.password)
    return asdict(store.login(body.email, body.password))


@router.post("/login", response_model=SessionResponse)
def login(body: AccountRequest, store: StoreDependency):
    return asdict(store.login(body.email, body.password))


# 접근 토큰이 만료되면 게임이 갱신 토큰으로 새 토큰을 받는다
@router.post("/refresh", response_model=SessionResponse)
def refresh(body: RefreshRequest, store: StoreDependency):
    return asdict(store.refresh(body.refresh_token))
