from typing import Annotated, Literal, Self
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    db: Literal["ok", "unavailable"]


class ProviderLimits(BaseModel):
    max_concurrent: PositiveInt
    max_requests_per_minute: PositiveInt
    max_requests_per_day: PositiveInt
    timeout_seconds: PositiveInt


ProviderState = Literal["AVAILABLE", "KEY_NOT_SET", "DISABLED", "UNAVAILABLE"]


class ProviderStatus(BaseModel):
    stt: ProviderState
    reasoner: ProviderState
    tts: Literal["CLIENT_DEPENDENT"] = "CLIENT_DEPENDENT"
    mode: Literal["FULL", "KEYLESS", "DEGRADED"]
    limits: ProviderLimits
    stt_verified: bool | None = None
    stt_last_success_at: datetime | None = None
    reasoning_last_success_at: datetime | None = None
    topic_generation: Literal["GROQ", "GEMINI", "UNAVAILABLE"] | None = None
    gemini_synthesis: Literal[True] | None = None
    gemini_diagnostics: Literal[True] | None = None
    analysis_error: str | None = None
    release_revision: str | None = None
    voice_access: Literal["PUBLIC", "INVITE_REQUIRED", "GUARD_NOT_CONFIGURED"] | None = None


TopicId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")]
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ConceptSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: TopicId
    label: NonEmptyText


class TopicSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: TopicId
    title: NonEmptyText
    description: NonEmptyText
    version: PositiveInt
    concepts: tuple[ConceptSummary, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_concepts(self) -> Self:
        if len({concept.id for concept in self.concepts}) != len(self.concepts):
            raise ValueError("Concept IDs must be unique within a topic.")
        return self


class ErrorDetail(BaseModel):
    code: str
    message: str
    retryable: bool


class ApiError(BaseModel):
    error: ErrorDetail
    request_id: str
