from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.sessions import RoundState, SessionInput


class DashboardState(RoundState):
    submitted_count: int
    classified_participant_count: int
    pending_count: int
    concepts_with_evidence: int
    supported_clusters: int
    cluster_count: int
    submitted_attempt_count: int
    processing_count: int
    failed_count: int
    finalizing: bool
    reflection_count: int
    reflections_with_evidence: int
    provider_mode: Literal["FULL", "KEYLESS", "DEGRADED"]


class ConceptStats(BaseModel):
    concept_id: str
    assigned_unique: int
    assessed_unique: int
    understood: int
    partial: int = 0
    eligible: int = 0
    misconception: int
    insufficient: int
    untested: int
    pending: int
    processing: int
    failed: int
    skipped: int
    expired: int
    misconception_rate: float | None
    label: str
    explanation: str
    status: str
    prerequisite_support: int


class Cluster(BaseModel):
    concept_id: str
    misconception_id: str
    count: int
    classified_denominator: int
    description: str
    evidence_strength: Literal["LIMITED", "SUPPORTED"]
    paraphrase: str | None = None


class Recommendation(BaseModel):
    intervention_id: str
    concept_ids: list[str]
    explanation: str
    steps: list[str]
    estimated_minutes: int
    affected_count: int
    downstream_count: int
    evidence_factor: float
    score: float
    simulation_id: str | None
    analogy: str | None = None
    demonstration: str | None = None
    reassessment_concept_ids: list[str]


class AllocationSummary(BaseModel):
    concept_id: str
    reason_code: str
    reason: str
    count: int
    classified: int
    pending: int


class Dashboard(BaseModel):
    state: DashboardState
    concepts: list[ConceptStats]
    clusters: list[Cluster]
    recommendations: list[Recommendation]
    allocation_summary: list[AllocationSummary]
    narrative: list[str] = Field(default_factory=list)
    evidence_matrix: list[dict[str, str]] = Field(default_factory=list)
    report_status: Literal["LIVE", "FINALIZING", "READY", "READY_WITH_LIMITATIONS"] = "LIVE"
    review_plan: list[Recommendation] = Field(default_factory=list)
    synthesis_note: str | None = None


class InterventionRequest(SessionInput):
    minutes: Annotated[int, Field(strict=True, ge=1, le=15)]


class InterventionPlan(BaseModel):
    minutes: int
    recommendations: list[Recommendation]
    steps: list[Recommendation]
    planned_minutes: int
    reassessment_minutes: int
    message: str
