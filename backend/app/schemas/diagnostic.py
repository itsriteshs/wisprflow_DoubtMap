from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.sessions import Language, SessionInput


class Answer(SessionInput):
    attempt_id: UUID
    turn_index: Annotated[int, Field(strict=True, ge=0, le=2)]
    transcript: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    input_mode: Literal["VOICE", "TEXT"]
    transcript_status: Literal["CONFIRMED", "EDITED"]


class AssignmentView(BaseModel):
    assignment_id: UUID
    concept_id: str
    question_text: str
    question_id: str
    followup_count: int
    turn_index: int
    status: Literal["ASSIGNED", "PROCESSING", "FOLLOWUP"]
    deadline_at: datetime
    server_now: datetime
    language: Language
    question_language: Language | None = None


class NextAssignment(BaseModel):
    assignment: AssignmentView | None
    state: Literal["ASSIGNED", "PROCESSING", "FOLLOWUP", "COMPLETE", "LOBBY"]
    reason: str | None = None


class AnswerResult(BaseModel):
    state: Literal["FOLLOWUP", "COMPLETE", "PROCESSING"]
    assignment: AssignmentView | None = None
    message: str


class Evidence(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    turn_index: int
    quote: str


class DiagnosticResult(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    decision: Literal["FOLLOWUP", "UNDERSTOOD", "MISCONCEPTION", "INSUFFICIENT"]
    misconception_id: str | None
    evidence: list[Evidence]
    rationale: str
    followup_question_id: str | None
    followup_text: str | None
    suspected_prerequisite_ids: list[str]
