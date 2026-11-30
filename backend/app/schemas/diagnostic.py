from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, StringConstraints

from app.schemas.sessions import Language, SessionInput


class Answer(SessionInput):
    attempt_id: UUID
    turn_index: Annotated[int, Field(strict=True, ge=0, le=2)]
    transcript: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    input_mode: Literal["VOICE", "TEXT"]
    transcript_status: Literal["CONFIRMED", "EDITED"]
    basic_checking: bool = False
    allow_gemini: bool = False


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
    state: Literal["ASSIGNED", "PROCESSING", "FOLLOWUP", "COMPLETE", "LOBBY", "REFLECTION"]
    reason: str | None = None


class AnswerResult(BaseModel):
    state: Literal["FOLLOWUP", "COMPLETE", "PROCESSING", "FAILED"]
    assignment: AssignmentView | None = None
    message: str
    participant_complete: bool | None = None


class RecapConcept(BaseModel):
    concept_id: str
    label: str
    status: Literal["UNDERSTOOD", "PARTIALLY_UNDERSTOOD", "MISCONCEPTION", "INSUFFICIENT", "UNTESTED", "FAILED", "SKIPPED", "EXPIRED"]
    explanation: str | None = None
    example: str | None = None
    demonstrated: str | None = None
    missing: str | None = None
    excerpt: str | None = None
    tentative: bool = False
    next_step: str | None = None


class StudentRecap(BaseModel):
    status: Literal["WAITING", "FINALIZING", "READY"]
    concepts: list[RecapConcept] = Field(default_factory=list)
    answered_questions: int = 0
    reflection_answered: bool = False
    unresolved_checks: int = 0


class ReflectionSubmission(SessionInput):
    submission_id: UUID
    transcript: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    allow_gemini: bool = False


class ReflectionReceipt(BaseModel):
    saved: bool


class Evidence(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    turn_index: int
    quote: str


class DiagnosticResult(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    decision: Literal["FOLLOWUP", "UNDERSTOOD", "PARTIALLY_UNDERSTOOD", "MISCONCEPTION", "INSUFFICIENT"]
    misconception_id: str | None
    evidence: list[Evidence]
    rationale: str
    followup_question_id: str | None
    followup_text: str | None
    suspected_prerequisite_ids: list[str]
    turn_outcome: Literal["UNDERSTOOD", "PARTIALLY_UNDERSTOOD", "MISCONCEPTION", "INSUFFICIENT_EVIDENCE"] | None = None
    demonstrated: str | None = None
    missing: str | None = None
    tentative: bool | None = None
    educational_explanation: str | None = None
    clarification: str | None = None
    _provider: str | None = PrivateAttr(default=None)
    _model: str | None = PrivateAttr(default=None)
