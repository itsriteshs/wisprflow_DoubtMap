from uuid import UUID

from pydantic import BaseModel


class Transitions(BaseModel):
    u_u: int
    u_m: int
    m_u: int
    m_m: int


class ConceptComparison(BaseModel):
    concept_id: str
    matched_classified: int
    before_understood: int
    after_understood: int
    before_misconception: int
    after_misconception: int
    transitions: Transitions
    delta_percentage_points: float | None
    before_only_classified: int
    after_only_classified: int
    insufficient_excluded: int


class Participation(BaseModel):
    initial_joined: int
    reassessment_joined: int
    returning_joined: int
    new_joined: int


class Comparison(BaseModel):
    initial_round_id: UUID
    reassessment_round_id: UUID
    finalized: bool
    participation: Participation
    comparison: list[ConceptComparison]
