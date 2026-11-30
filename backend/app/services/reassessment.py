from collections import defaultdict
from uuid import UUID

from sqlalchemy import select

from app.domain.errors import DomainError
from app.models.diagnostic import Assignment, Diagnosis
from app.models.sessions import Round, RoundMember
from app.repositories.diagnostic import finalizing
from app.schemas.reassessment import Comparison, ConceptComparison, Participation, Transitions


CLASSIFIED = {"UNDERSTOOD", "MISCONCEPTION"}


def compare_concept(concept_id, before, after):
    before_classified = {person for person, outcome in before.items() if outcome in CLASSIFIED}
    after_classified = {person for person, outcome in after.items() if outcome in CLASSIFIED}
    matched = before_classified & after_classified
    u_u = sum(before[person] == after[person] == "UNDERSTOOD" for person in matched)
    m_m = sum(before[person] == after[person] == "MISCONCEPTION" for person in matched)
    u_m = sum(before[person] == "UNDERSTOOD" and after[person] == "MISCONCEPTION" for person in matched)
    m_u = len(matched) - u_u - m_m - u_m
    # Exclusive of classified-only groups. Those groups already include cases
    # where the other round recorded insufficient evidence.
    insufficient = {person for person, outcome in (*before.items(), *after.items()) if outcome == "INSUFFICIENT"}
    return ConceptComparison(
        concept_id=concept_id, matched_classified=len(matched),
        before_understood=u_u + u_m, after_understood=u_u + m_u,
        before_misconception=m_u + m_m, after_misconception=u_m + m_m,
        transitions=Transitions(u_u=u_u, u_m=u_m, m_u=m_u, m_m=m_m),
        delta_percentage_points=100 * (m_u - u_m) / len(matched) if matched else None,
        before_only_classified=len(before_classified - matched), after_only_classified=len(after_classified - matched),
        insufficient_excluded=len(insufficient - before_classified - after_classified),
    )


def comparison_view(db, reassess):
    parent = db.get(Round, reassess.parent_round_id) if reassess.parent_round_id else None
    if (reassess.kind != "REASSESS" or parent is None or parent.kind != "INITIAL"
            or parent.session_id != reassess.session_id or parent.status != "COMPLETE"):
        raise DomainError(409, "COMPARISON_UNAVAILABLE", "Comparison requires a reassessment and its completed initial round.")
    rounds = (parent.id, reassess.id)
    members: dict[UUID, set[UUID]] = defaultdict(set)
    for round_id, person in db.execute(select(RoundMember.round_id, RoundMember.participant_id)
                                       .where(RoundMember.round_id.in_(rounds))):
        members[round_id].add(person)
    outcomes = defaultdict(dict)
    rows = db.execute(select(Assignment.round_id, Assignment.concept_id, Assignment.participant_id, Diagnosis.outcome)
                      .join(Diagnosis, Diagnosis.assignment_id == Assignment.id)
                      .where(Assignment.round_id.in_(rounds), Assignment.finished_at.is_not(None),
                             Diagnosis.method != "UNAVAILABLE",
                             Assignment.concept_id.in_(reassess.focus_concept_ids)))
    for round_id, concept, person, outcome in rows:
        outcomes[round_id, concept][person] = outcome

    before, after = (members[round_id] for round_id in rounds)
    return Comparison(
        initial_round_id=parent.id, reassessment_round_id=reassess.id,
        finalized=reassess.status == "COMPLETE" and not finalizing(db, reassess.id),
        participation=Participation(initial_joined=len(before), reassessment_joined=len(after),
                                    returning_joined=len(before & after), new_joined=len(after - before)),
        comparison=[compare_concept(concept, outcomes[parent.id, concept], outcomes[reassess.id, concept])
                    for concept in reassess.focus_concept_ids],
    )
