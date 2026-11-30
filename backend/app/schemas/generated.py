import re
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.foundation import TopicId
from app.schemas.sessions import Duration, ExpectedSize
from app.schemas.topics import ApprovedGraph


def plain_curriculum(value: str) -> str:
    if re.search(r"https?://|www\.|<\s*/?\s*(?:script|iframe)\b|```|[\x00-\x08\x0b\x0c\x0e-\x1f]", value, re.I):
        raise ValueError("Use plain-text teaching material without links, markup, or code fences.")
    return value


Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=320), AfterValidator(plain_curriculum)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1600)]
Revision = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ProposedConcept(Strict):
    id: TopicId
    label: Short
    description: Short
    prerequisite_ids: list[TopicId] = Field(max_length=6)
    prerequisite_evidence: Short | None
    initial: Short
    probe: Short
    reassessment: Short
    rubric: Short
    misconception: Short
    misconception_evidence: Short
    correction: Short
    example: Short

    @model_validator(mode="after")
    def distinct_questions(self) -> Self:
        normalized = {" ".join(text.casefold().strip("?.!").split())
                      for text in (self.initial, self.probe, self.reassessment)}
        if len(normalized) != 3:
            raise ValueError("A concept needs distinct initial, follow-up and reassessment questions.")
        if bool(self.prerequisite_ids) != bool(self.prerequisite_evidence):
            raise ValueError("Provide a rationale for proposed prerequisites.")
        return self


class GeneratedLesson(Strict):
    title: Short
    description: Short
    concepts: list[ProposedConcept] = Field(min_length=1, max_length=7)
    objectives: list[TopicId] = Field(min_length=1, max_length=7)
    duration_seconds: Duration | None
    expected_size: ExpectedSize | None

    @model_validator(mode="after")
    def selected_concepts(self) -> Self:
        ids = {item.id for item in self.concepts}
        if (len(ids) != len(self.concepts) or len(set(self.objectives)) != len(self.objectives)
                or not set(self.objectives) <= ids or any(len(item.id) > 40 for item in self.concepts)):
            raise ValueError("Use unique known concept IDs and select existing objectives.")
        return self


class GenerateDraft(Strict):
    notes: Notes
    share_with_provider: bool


class EditGenerated(Strict):
    revision: Revision
    lesson: GeneratedLesson


class GeneratedDraft(BaseModel):
    topic_id: TopicId
    revision: Revision
    provider: str
    lesson: GeneratedLesson
    preview: ApprovedGraph
