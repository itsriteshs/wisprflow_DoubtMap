from datetime import datetime
import re
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, field_validator, model_validator

from app.schemas.foundation import TopicId
from app.schemas.topics import ApprovedGraph


SessionCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{8}$")]
Language = Literal["en", "hi", "ta", "hinglish", "tanglish"]
RoundKind = Literal["INITIAL", "REASSESS"]
RoundStatus = Literal["LOBBY", "ACTIVE", "COMPLETE"]
Duration = Annotated[int, Field(strict=True, ge=30, le=300)]
ExpectedSize = Annotated[int, Field(strict=True, ge=1, le=1000)]


class SessionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateSession(SessionInput):
    teacher_token: SecretStr
    topic_id: TopicId
    objective_ids: list[TopicId] = Field(min_length=1, max_length=50)
    duration_seconds: Duration
    expected_size: ExpectedSize | None = None

    @field_validator("teacher_token")
    @classmethod
    def validate_token(cls, value: SecretStr) -> SecretStr:
        return validate_capability(value, "t_")

    @model_validator(mode="after")
    def validate_objectives(self) -> Self:
        if len(set(self.objective_ids)) != len(self.objective_ids):
            raise ValueError("Learning objectives must be unique.")
        return self


class JoinSession(SessionInput):
    participant_token: SecretStr
    language: Language
    consent: Literal[True]

    @field_validator("consent", mode="before")
    @classmethod
    def require_explicit_consent(cls, value: object) -> object:
        if value is not True:
            raise ValueError("Joining requires explicit consent.")
        return value

    @field_validator("participant_token")
    @classmethod
    def validate_token(cls, value: SecretStr) -> SecretStr:
        return validate_capability(value, "s_")


def validate_capability(value: SecretStr, prefix: str) -> SecretStr:
    if not re.fullmatch(prefix + r"[0-9a-f]{64}", value.get_secret_value()):
        raise ValueError("Invalid capability token format.")
    return value


class StudentRoundState(BaseModel):
    round_id: UUID
    number: int
    kind: RoundKind
    status: RoundStatus
    started_at: datetime | None
    deadline_at: datetime | None
    completed_at: datetime | None
    duration_seconds: Duration
    server_now: datetime
    focus_concept_ids: list[str]
    version: int


class RoundState(StudentRoundState):
    joined_count: int
    completed_count: int
    expected_size: ExpectedSize | None


class TeacherSession(BaseModel):
    code: SessionCode
    round_state: RoundState
    approved_graph: ApprovedGraph


class JoinedSession(BaseModel):
    participant_id: UUID
    round_state: StudentRoundState


class StudentSession(JoinedSession):
    language: Language
    topic_title: str
