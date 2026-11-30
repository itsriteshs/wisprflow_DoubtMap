from graphlib import CycleError, TopologicalSorter
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.schemas.foundation import ConceptSummary, NonEmptyText, TopicId, TopicSummary


class PackRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Source(PackRecord):
    id: TopicId
    url: HttpUrl


class DiagnosticRule(PackRecord):
    all_of: tuple[tuple[NonEmptyText, ...], ...] = Field(min_length=1)
    unless: tuple[NonEmptyText, ...] = ()
    misconception_id: NonEmptyText | None = None
    prerequisite_hints: dict[TopicId, tuple[NonEmptyText, ...]] = Field(default_factory=dict)


class Concept(ConceptSummary):
    description: NonEmptyText
    required_reasoning: tuple[NonEmptyText, ...] = Field(min_length=1)
    prerequisite_ids: tuple[TopicId, ...] = ()
    diagnostic_rules: tuple[DiagnosticRule, ...] = ()
    initial_probe_rules: tuple[DiagnosticRule, ...] = ()


class Edge(PackRecord):
    prerequisite: TopicId = Field(alias="from")
    dependent: TopicId = Field(alias="to")
    rationale: NonEmptyText
    source_ref: TopicId | None


class Question(PackRecord):
    id: TopicId
    concept_id: TopicId
    kind: Literal["INITIAL", "FOLLOWUP", "REASSESS"]
    text_by_language: dict[str, NonEmptyText]
    rubric: tuple[NonEmptyText, ...] = Field(min_length=1)
    misconception_ids: tuple[NonEmptyText, ...]
    followup_ids: tuple[TopicId, ...]
    difficulty: Literal["BASIC", "APPLIED"]


class Misconception(PackRecord):
    id: NonEmptyText
    concept_id: TopicId
    description: NonEmptyText
    positive_evidence: tuple[NonEmptyText, ...] = Field(min_length=1)
    counterevidence: tuple[NonEmptyText, ...] = Field(min_length=1)
    followup_question_ids: tuple[TopicId, ...] = Field(min_length=1)
    intervention_id: TopicId
    confirm_in_followup: bool = False


class Intervention(PackRecord):
    id: TopicId
    concept_ids: tuple[TopicId, ...] = Field(min_length=1)
    explanation: NonEmptyText
    steps: tuple[NonEmptyText, ...] = Field(min_length=1)
    estimated_minutes: int = Field(ge=1, le=15)
    analogy: NonEmptyText | None = None
    demonstration: NonEmptyText | None = None
    simulation_id: TopicId | None = None


class PublicEdge(PackRecord):
    prerequisite: TopicId = Field(alias="from")
    dependent: TopicId = Field(alias="to")


class PreviewQuestion(PackRecord):
    id: TopicId
    concept_id: TopicId
    kind: Literal["INITIAL", "FOLLOWUP", "REASSESS"]
    text: NonEmptyText
    languages: tuple[str, ...]


class ApprovedGraph(TopicSummary):
    objective_ids: tuple[TopicId, ...]
    edges: tuple[PublicEdge, ...]
    questions: tuple[NonEmptyText, ...] = ()
    question_bank: tuple[PreviewQuestion, ...] = ()


def unique_keys(values, label: str) -> set[str]:
    items = list(values)
    if len(set(items)) != len(items):
        raise ValueError(f"Duplicate {label}.")
    return set(items)


class TopicPack(TopicSummary):
    provenance: Literal["CURATED", "TEACHER_REVIEWED"] = "CURATED"
    source_refs: tuple[Source, ...]
    concepts: tuple[Concept, ...] = Field(min_length=1)
    edges: tuple[Edge, ...]
    questions: tuple[Question, ...] = Field(min_length=1)
    misconceptions: tuple[Misconception, ...]
    interventions: tuple[Intervention, ...]
    simulation_id: TopicId | None = None
    speech_terms: tuple[NonEmptyText, ...] = Field(default=(), max_length=20)

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        sources = unique_keys((source.id for source in self.source_refs), "source ID")
        if (self.provenance == "CURATED" and not sources) or (self.provenance == "TEACHER_REVIEWED" and sources):
            raise ValueError("Curated topics require sources. Generated drafts use teacher-reviewed provenance.")
        concepts = {concept.id: concept for concept in self.concepts}
        edges = {(edge.prerequisite, edge.dependent) for edge in self.edges}
        if len(edges) != len(self.edges):
            raise ValueError("Duplicate prerequisite edge.")
        if any(
            edge.prerequisite not in concepts or edge.dependent not in concepts
            or (edge.source_ref not in sources if self.provenance == "CURATED" else edge.source_ref is not None)
            for edge in self.edges
        ):
            raise ValueError("Invalid prerequisite or source reference.")
        graph = {}
        for concept in self.concepts:
            prerequisites = unique_keys(concept.prerequisite_ids, "prerequisite ID")
            if prerequisites != {start for start, end in edges if end == concept.id}:
                raise ValueError("Concept prerequisites must match the approved edges.")
            graph[concept.id] = prerequisites
        try:
            tuple(TopologicalSorter(graph).static_order())
        except CycleError as error:
            raise ValueError("Concept prerequisites contain a cycle.") from error

        unique_keys((q.id for q in self.questions), "question ID")
        unique_keys((m.id for m in self.misconceptions), "misconception ID")
        unique_keys((item.id for item in self.interventions), "intervention ID")
        questions = {q.id: q for q in self.questions}
        misconceptions = {m.id: m for m in self.misconceptions}
        interventions = {item.id: item for item in self.interventions}
        for concept in self.concepts:
            for rule in (*concept.diagnostic_rules, *concept.initial_probe_rules):
                if not set(rule.prerequisite_hints) <= set(concept.prerequisite_ids):
                    raise ValueError("Diagnostic rules must reference approved prerequisites.")
                identifier = rule.misconception_id
                if identifier is not None and (identifier not in misconceptions
                        or misconceptions[identifier].concept_id != concept.id):
                    raise ValueError("Invalid diagnostic rule misconception reference.")
        for item in self.interventions:
            if not unique_keys(item.concept_ids, "intervention concept") <= concepts.keys():
                raise ValueError("Invalid intervention concept.")
            if item.simulation_id and item.simulation_id != self.simulation_id:
                raise ValueError("Invalid intervention simulation reference.")
        for m in self.misconceptions:
            if m.concept_id not in concepts or m.intervention_id not in interventions:
                raise ValueError("Invalid misconception concept or intervention.")
            if m.concept_id not in interventions[m.intervention_id].concept_ids:
                raise ValueError("Misconception intervention must cover the concept.")
            self.validate_followups(m.followup_question_ids, m.concept_id, questions)
        for q in self.questions:
            if q.concept_id not in concepts or "en" not in q.text_by_language:
                raise ValueError("Invalid question concept or missing canonical question text.")
            for identifier in unique_keys(q.misconception_ids, "question misconception"):
                if identifier not in misconceptions or misconceptions[identifier].concept_id != q.concept_id:
                    raise ValueError("Invalid question misconception reference.")
            if q.kind != "INITIAL" and q.followup_ids:
                raise ValueError("Only initial questions may attach follow-up references.")
            self.validate_followups(q.followup_ids, q.concept_id, questions)
        for concept_id in concepts:
            kinds = {q.kind for q in self.questions if q.concept_id == concept_id}
            if kinds != {"INITIAL", "FOLLOWUP", "REASSESS"}:
                raise ValueError("Each concept requires initial, follow-up and reassessment questions.")
        return self

    @staticmethod
    def validate_followups(ids, concept_id: str, questions: dict[str, Question]) -> None:
        for identifier in unique_keys(ids, "follow-up reference"):
            question = questions.get(identifier)
            if question is None or question.kind != "FOLLOWUP" or question.concept_id != concept_id:
                raise ValueError("Invalid follow-up question reference.")
