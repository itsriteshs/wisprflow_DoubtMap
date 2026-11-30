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
    draft_revision: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None
    mode: Literal["QUICK", "BALANCED", "OPEN"] = "QUICK"
    final_reflection: Annotated[bool, Field(strict=True)] = False

    @field_validator("teacher_token")
    @classmethod
    def validate_token(cls, value: SecretStr) -> SecretStr:
        return validate_capability(value, "t_")

    @model_validator(mode="after")
    def validate_objectives(self) -> Self:
        if len(set(self.objective_ids)) != len(self.objective_ids):
            raise ValueError("Learning objectives must be unique.")
        if self.topic_id.startswith("generated_") != (self.draft_revision is not None):
            raise ValueError("A generated topic requires its reviewed draft revision.")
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


Threshold = Literal[4, 8, 16, 32]


class SimulationConfig(BaseModel):
    threshold: Threshold
    show_misconception: bool


class SimulationPatch(SessionInput):
    model_config = ConfigDict(strict=True, extra="forbid")

    threshold: Threshold | None = None
    show_misconception: bool | None = None

    @model_validator(mode="after")
    def require_update(self) -> Self:
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Supply a threshold or visibility value.")
        return self

    @field_validator("threshold", mode="before")
    @classmethod
    def require_integer(cls, value):
        if type(value) is not int:
            raise ValueError("Threshold must be an integer.")
        return value


class ReassessmentRequest(SessionInput):
    operation_id: UUID
    concept_ids: list[TopicId] = Field(min_length=1, max_length=50)
    duration_seconds: Duration

    @model_validator(mode="after")
    def unique_concepts(self) -> Self:
        if len(set(self.concept_ids)) != len(self.concept_ids):
            raise ValueError("Reassessment concepts must be unique.")
        return self


class TeacherSession(BaseModel):
    code: SessionCode
    round_state: RoundState
    approved_graph: ApprovedGraph
    simulation: SimulationConfig | None = None
    parent_round_id: UUID | None = None


class JoinedSession(BaseModel):
    participant_id: UUID
    round_state: StudentRoundState


class StudentSession(JoinedSession):
    is_round_member: bool
    language: Language
    topic_title: str
    previous_round_id: UUID | None = None
