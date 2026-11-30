from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.sessions import Language, SessionCode


VoicePurpose = Literal["TEACHER_DRAFT", "STUDENT_VOICE_CHECK", "STUDENT_ANSWER", "STUDENT_REFLECTION"]
UncertaintyFlag = Literal["POSSIBLE_SILENCE", "LOW_SEGMENT_CONFIDENCE", "REPETITION"]


class VoiceScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: VoicePurpose
    language: Language | None = None
    code: SessionCode | None = None
    round_id: UUID | None = None
    assignment_id: UUID | None = None

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if self.purpose == "STUDENT_ANSWER":
            if not (self.code and self.round_id and self.assignment_id):
                raise ValueError("An assessment response needs a session, round and assignment.")
        elif self.assignment_id is not None:
            raise ValueError("Only assessment responses can specify an assignment.")
        if self.purpose in {"STUDENT_VOICE_CHECK", "STUDENT_REFLECTION"} and not (self.code and self.round_id):
            raise ValueError("Student voice checks require a session and round.")
        if self.round_id is not None and self.code is None:
            raise ValueError("A round requires a session.")
        return self


class Transcription(BaseModel):
    transcript: str = Field(min_length=1, max_length=8000)
    detected_language: str | None = None
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)
    requires_confirmation: Literal[True] = True
