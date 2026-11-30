import re
from urllib.parse import urlsplit
from typing import Literal

from pydantic import Field, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings
from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    postgres_url: SecretStr = Field(default=SecretStr(""), validation_alias="DATABASE_URL")
    postgres_host: str = "db"
    postgres_db: str = "doubtmap"
    postgres_user: str = "doubtmap"
    postgres_password: SecretStr = SecretStr("doubtmap_local_only")

    groq_api_key: SecretStr = SecretStr("")
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_stt_tamil_model: str = ""
    groq_llm_model: str = "openai/gpt-oss-20b"
    ai_enabled: bool = False
    public_ai_enabled: bool = False
    ai_trusted_origin: str = ""
    ai_invite_code: SecretStr = SecretStr("")
    ai_max_concurrent: PositiveInt = 2
    ai_max_requests_per_minute: PositiveInt = 15
    ai_max_requests_per_day: PositiveInt = 150
    ai_timeout_seconds: PositiveInt = 12
    topic_generation_provider: Literal["groq", "gemini"] = "groq"
    gemini_enabled: bool = False
    gemini_synthesis_enabled: bool = False
    gemini_diagnostics_enabled: bool = False
    diagnostic_provider: Literal["groq", "gemini"] = "groq"
    classroom_synthesis_provider: Literal["off", "groq", "gemini"] = "off"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    gemini_timeout_seconds: PositiveInt = 20
    gemini_max_output_tokens: PositiveInt = 4000
    gemini_max_requests_per_minute: PositiveInt = 3
    gemini_max_requests_per_day: PositiveInt = 20
    data_retention_hours: PositiveInt = 24
    doubtmap_release_sha: str = ""

    @field_validator("gemini_model")
    @classmethod
    def validate_gemini_model(cls, value: str) -> str:
        if value and not re.fullmatch(r"gemini-[a-z0-9.-]{1,64}", value):
            raise ValueError("Supply a Gemini model ID without a path.")
        return value

    @field_validator("ai_trusted_origin")
    @classmethod
    def validate_trusted_origin(cls, value: str) -> str:
        if not value:
            return value
        parsed = urlsplit(value)
        loopback_http = parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if ((parsed.scheme != "https" and not loopback_http) or not parsed.hostname or parsed.username is not None
                or value != f"{parsed.scheme}://{parsed.netloc}" or any(char.isspace() for char in value)):
            raise ValueError("Set AI_TRUSTED_ORIGIN to one HTTPS or HTTP loopback origin without a path.")
        return value

    @property
    def database_url(self) -> URL:
        configured = self.postgres_url.get_secret_value()
        if configured:
            try:
                url = make_url(configured)
            except (ArgumentError, ValueError):
                raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL.") from None
            if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"} or not url.host or not url.database:
                raise ValueError("DATABASE_URL must address a PostgreSQL host and database.")
            return url.set(drivername="postgresql+psycopg")
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            database=self.postgres_db,
        )


settings = Settings()
