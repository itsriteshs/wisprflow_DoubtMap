from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.foundation import TopicId
from app.schemas.sessions import Language, SessionCode


class DraftContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    topic_id: TopicId | None = None
    concept_ids: list[TopicId] = Field(default_factory=list, max_length=50)
    duration_seconds: int | None = None
    expected_size: Annotated[int, Field(ge=1, le=1000)] | None = None


class IntentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    transcript: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    code: SessionCode | None = None
    draft: DraftContext | None = None
    language: Language | None = None


class TeacherIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    action: Literal[
        "CREATE_DRAFT", "MODIFY_DRAFT", "CONFIRM_DRAFT", "START_ROUND", "REQUEST_INTERVENTION",
        "OPEN_SIMULATION", "UPDATE_SIMULATION", "START_REASSESSMENT", "CLARIFY", "UNSUPPORTED",
    ]
    topic_id: str | None
    concept_ids: list[str]
    duration_seconds: int | None
    expected_size: int | None
    minutes: int | None
    threshold: int | None
    show_misconception: bool | None
    message: str


class TeacherIntentReport(TeacherIntent):
    method: Literal["BASIC", "LLM"]


def pending(
    action: Literal["CREATE_DRAFT", "MODIFY_DRAFT", "CONFIRM_DRAFT", "START_ROUND", "REQUEST_INTERVENTION",
                    "OPEN_SIMULATION", "UPDATE_SIMULATION", "START_REASSESSMENT", "CLARIFY", "UNSUPPORTED"],
    message: str, *, topic_id: str | None = None, concept_ids: list[str] | None = None,
    duration_seconds: int | None = None, expected_size: int | None = None, minutes: int | None = None,
    threshold: int | None = None, show_misconception: bool | None = None,
) -> TeacherIntent:
    return TeacherIntent(
        action=action, message=message, topic_id=topic_id, concept_ids=concept_ids or [],
        duration_seconds=duration_seconds, expected_size=expected_size, minutes=minutes,
        threshold=threshold, show_misconception=show_misconception,
    )
