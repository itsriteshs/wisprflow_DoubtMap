from collections import defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import select

from app.models.diagnostic import Assignment, Diagnosis
from app.models.sessions import RoundMember


@dataclass
class ConceptEvidence:
    assigned: int = 0
    understood: int = 0
    misconception: int = 0
    insufficient: int = 0
    pending: int = 0
    clusters: dict[str, set[UUID]] = field(default_factory=lambda: defaultdict(set))
    hint_sources: dict[str, set[UUID]] = field(default_factory=lambda: defaultdict(set))

    @property
    def classified(self):
        return self.understood + self.misconception

    @property
    def hints(self):
        return len(set().union(*self.hint_sources.values()))

    @property
    def emerging(self):
        return {identifier for identifier, people in self.clusters.items() if 1 <= len(people) <= 2}


@dataclass
class Investigation:
    concepts: dict[str, ConceptEvidence]
    joined: int
    completed: int
    submitted: set[UUID]
    classified: set[UUID]
    seen: set[str]


def read_investigation(db, round_, pack, participant_id=None):
    concepts = {concept: ConceptEvidence() for concept in round_.focus_concept_ids}
    edges = {(edge.prerequisite, edge.dependent) for edge in pack.edges}
    approved = {(item.concept_id, item.id) for item in pack.misconceptions}
    members = db.execute(select(RoundMember.participant_id, RoundMember.completed_at)
                         .where(RoundMember.round_id == round_.id)).all()
    rows = db.execute(select(
        Assignment.concept_id, Assignment.participant_id,
        Diagnosis.outcome, Diagnosis.misconception_id, Diagnosis.suspected_prerequisite_ids,
    ).outerjoin(Diagnosis, Diagnosis.assignment_id == Assignment.id)
      .where(Assignment.round_id == round_.id))
    data = Investigation(concepts, len(members), sum(at is not None for _, at in members), set(), set(), set())
    for concept, participant, outcome, misconception, hints in rows:
        if concept not in concepts:
            continue
        evidence = concepts[concept]
        evidence.assigned += 1
        if participant == participant_id:
            data.seen.add(concept)
        if outcome is None:
            evidence.pending += 1
        elif outcome == "UNDERSTOOD":
            evidence.understood += 1
            data.classified.add(participant)
        elif outcome == "MISCONCEPTION" and (concept, misconception) in approved:
            evidence.misconception += 1
            data.classified.add(participant)
            evidence.clusters[misconception].add(participant)
            for hint in hints or ():
                if hint in concepts and (hint, concept) in edges:
                    concepts[hint].hint_sources[concept].add(participant)
        else:
            evidence.insufficient += 1
    return data


def include_submissions(db, round_id, data):
    # A confirmed submission counts toward participation even while evaluation is pending.
    from app.models.diagnostic import Attempt

    data.submitted = set(db.scalars(select(Assignment.participant_id).join(
        Attempt, Attempt.assignment_id == Assignment.id,
    ).where(Assignment.round_id == round_id).distinct()))
    return data
