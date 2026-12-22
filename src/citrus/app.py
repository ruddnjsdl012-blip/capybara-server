import random

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.citrus.config import CitrusSettings
from src.citrus.errors import CitrusError
from src.citrus.routers import auth, daily, player, specs
from src.citrus.services.clock import Clock
from src.citrus.stores.base import CitrusStore
from src.citrus.stores.local_store import LocalStore


def make_store(settings: CitrusSettings) -> CitrusStore:
    if settings.citrus_store == "local":
        return LocalStore(settings.citrus_local_path, settings.citrus_local_token_seconds)

    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise RuntimeError("SUPABASE_URL과 SUPABASE_PUBLISHABLE_KEY를 .env에 적거나 CITRUS_STORE=local로 켜세요.")

    # 로컬로 켤 때는 supabase 패키지를 읽지 않아 빨리 켜진다
    from src.citrus.stores.supabase_store import SupabaseStore

    return SupabaseStore(settings.supabase_url, settings.supabase_publishable_key)


# 앱을 조립한다. 테스트는 저장소, 시계, 난수를 바꿔 끼운다
def create_app(
    settings: CitrusSettings | None = None,
    store: CitrusStore | None = None,
    clock: Clock | None = None,
    rng: random.Random | None = None,
) -> FastAPI:
    settings = settings or CitrusSettings()
    application = FastAPI(title="카피바라 귤 왕국 서버")
    application.state.store = store or make_store(settings)
    application.state.clock = clock or Clock()
    application.state.rng = rng or random.SystemRandom()

    # itch.io 같은 다른 사이트의 게임이 이 서버를 부를 수 있게 허용한다. 쿠키는 쓰지 않는다
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=3600,
    )

    @application.exception_handler(CitrusError)
    def handle_citrus_error(request: Request, error: CitrusError):
        return JSONResponse({"code": error.code, "message": error.message}, status_code=error.status_code)

    # 형식이 틀린 요청. 보낸 값(비밀번호나 무한대)을 응답에 되돌려 담지 않는다
    @application.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, error: RequestValidationError):
        fields = ", ".join(".".join(str(part) for part in item["loc"][1:]) for item in error.errors())
        return JSONResponse({"code": "invalid_request", "message": f"요청 값이 올바르지 않습니다: {fields}"}, status_code=422)

    # 서버가 켜져 있는지와 기획 값 테이블을 읽을 수 있는지 알려 준다
    @application.get("/citrus/health")
    def health():
        current = application.state.store
        current.get_table("balance")
        return {"status": "ok", "store": current.name}

    for router in (auth.router, specs.router, player.router, daily.router):
        application.include_router(router)
    return application
