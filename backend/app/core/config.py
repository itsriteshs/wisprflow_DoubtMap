from pydantic import PositiveInt, SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    postgres_host: str = "db"
    postgres_db: str = "doubtmap"
    postgres_user: str = "doubtmap"
    postgres_password: SecretStr = SecretStr("doubtmap_local_only")

    groq_api_key: SecretStr = SecretStr("")
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_llm_model: str = "openai/gpt-oss-20b"
    ai_enabled: bool = False
    public_ai_enabled: bool = False
    ai_invite_code: SecretStr = SecretStr("")
    ai_max_concurrent: PositiveInt = 2
    ai_max_requests_per_minute: PositiveInt = 15
    ai_max_requests_per_day: PositiveInt = 150
    ai_timeout_seconds: PositiveInt = 12
    data_retention_hours: PositiveInt = 24

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            database=self.postgres_db,
        )


settings = Settings()
