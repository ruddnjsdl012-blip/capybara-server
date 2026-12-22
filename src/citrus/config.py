from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


# 귤 농장 서버의 설정. 기존 서버의 .env를 같이 읽되 모르는 값은 무시한다
class CitrusSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", ".env.citrus"), extra="ignore")

    # supabase: 실제 데이터베이스, local: 내 컴퓨터의 파일(개발과 테스트용)
    citrus_store: Literal["supabase", "local"] = "supabase"

    # 브라우저에서 이 서버를 부를 수 있는 사이트. 쉼표로 여러 개를 적는다
    citrus_allowed_origins: str = "*"

    # local 저장 파일의 자리와, 토큰이 살아 있는 시간(초)
    citrus_local_path: Path = Path(".local/citrus_store.json")
    citrus_local_token_seconds: int = 3600

    supabase_url: str = ""
    supabase_publishable_key: str = ""

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.citrus_allowed_origins.split(",") if origin.strip()]
