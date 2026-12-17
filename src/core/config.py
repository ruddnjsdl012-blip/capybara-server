from pydantic_settings import BaseSettings, SettingsConfigDict


# .env에서 읽어 오는 설정
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    supabase_url: str
    supabase_publishable_key: str


# 서버가 켜질 때 한 번 읽는다
settings = Settings()
