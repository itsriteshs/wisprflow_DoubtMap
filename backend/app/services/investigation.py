from collections import defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import func, select

from app.models.diagnostic import Assignment, Attempt, Diagnosis, Reflection
from app.models.sessions import RoundMember
from app.services.evidence import SUBSTANTIVE, reconciled


@dataclass
class ConceptEvidence:
    assigned: int = 0
    understood: int = 0
    partial: int = 0
    misconception: int = 0
    insufficient: int = 0
    pending: int = 0
    processing: int = 0
    failed: int = 0
    skipped: int = 0
    expired: int = 0
    reflected_only: int = 0
    clusters: dict[str, set[UUID]] = field(default_factory=lambda: defaultdict(set))
    hint_sources: dict[str, set[UUID]] = field(default_factory=lambda: defaultdict(set))

    @property
    def classified(self):
        return self.understood + self.partial + self.misconception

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
    attempts: int = 0
    participant_outcomes: dict[UUID, dict[str, str]] = field(default_factory=dict)
    reflection_failed: int = 0
    reflection_processing: int = 0


def read_investigation(db, round_, pack, participant_id=None):
    concepts = {concept: ConceptEvidence() for concept in round_.focus_concept_ids}
    edges = {(edge.prerequisite, edge.dependent) for edge in pack.edges}
    approved = {(item.concept_id, item.id) for item in pack.misconceptions}
    members = db.execute(select(RoundMember.participant_id, RoundMember.completed_at)
                         .where(RoundMember.round_id == round_.id)).all()
    rows = db.execute(select(
        Assignment.id, Assignment.concept_id, Assignment.participant_id, Assignment.status, Diagnosis.method,
        Diagnosis.outcome, Diagnosis.misconception_id, Diagnosis.suspected_prerequisite_ids,
    ).outerjoin(Diagnosis, Diagnosis.assignment_id == Assignment.id)
      .where(Assignment.round_id == round_.id))
    observations = defaultdict(list)
    failed_assignments = set()
    for assignment_id, analysis, state in db.execute(
        select(Attempt.assignment_id, Attempt.analysis, Attempt.state)
        .join(Assignment, Assignment.id == Attempt.assignment_id).where(Assignment.round_id == round_.id)
        .order_by(Attempt.turn_index)
    ):
        if analysis:
            observations[assignment_id].append(analysis)
        if state == "FAILED":
            failed_assignments.add(assignment_id)
    data = Investigation(concepts, len(members), sum(at is not None for _, at in members), set(), set(), set())
    data.participant_outcomes = {participant: {} for participant, _ in members}

    def count_finding(evidence, outcome, misconception, participant, concept, hints):
        data.classified.add(participant)
        if outcome == "UNDERSTOOD":
            evidence.understood += 1
        elif outcome == "PARTIALLY_UNDERSTOOD":
            evidence.partial += 1
        elif (concept, misconception) in approved:
            evidence.misconception += 1
            evidence.clusters[misconception].add(participant)
            for hint in hints or ():
                if hint in concepts and (hint, concept) in edges:
                    concepts[hint].hint_sources[concept].add(participant)

    for assignment_id, concept, participant, status, method, outcome, misconception, hints in rows:
        if concept not in concepts:
            continue
        evidence = concepts[concept]
        evidence.assigned += 1
        if participant == participant_id:
            data.seen.add(concept)
        person = data.participant_outcomes[participant]
        if method == "UNAVAILABLE":
            outcome = None
        if outcome not in SUBSTANTIVE and assignment_id in observations:
            current = reconciled(observations[assignment_id])
            if current["outcome"] in SUBSTANTIVE:
                outcome, misconception, hints = current["outcome"], current["misconception_id"], current["prerequisite_ids"]
        if status == "SKIPPED":
            evidence.skipped += 1
        elif status == "EXPIRED":
            evidence.expired += 1
        elif status in {"ASSIGNED", "PROCESSING", "FOLLOWUP"}:
            evidence.pending += 1
            evidence.processing += int(status == "PROCESSING")
        failed = assignment_id in failed_assignments or (status == "COMPLETE" and outcome is None)
        evidence.failed += int(failed)
        if outcome in SUBSTANTIVE:
            person[concept] = outcome
            count_finding(evidence, outcome, misconception, participant, concept, hints)
        elif outcome == "INSUFFICIENT" and status == "COMPLETE":
            person[concept] = "INSUFFICIENT"
            evidence.insufficient += 1
        else:
            person[concept] = "FAILED" if failed else "PENDING" if status in {"ASSIGNED", "PROCESSING", "FOLLOWUP"} else status

    for reflection in db.scalars(select(Reflection).where(Reflection.round_id == round_.id)):
        data.reflection_failed += int(reflection.analysis_state == "FAILED")
        data.reflection_processing += int(reflection.analysis_state == "PROCESSING")
        person = data.participant_outcomes.get(reflection.participant_id, {})
        for item in reflection.evidence:
            concept, outcome = item["concept_id"], item["outcome"]
            if concept not in concepts or outcome not in SUBSTANTIVE or person.get(concept) in SUBSTANTIVE:
                continue
            evidence = concepts[concept]
            if concept not in person:
                evidence.reflected_only += 1
            elif person[concept] == "INSUFFICIENT":
                evidence.insufficient -= 1
            person[concept] = outcome
            count_finding(evidence, outcome, item.get("misconception_id"), reflection.participant_id, concept, ())
    return data


def include_submissions(db, round_id, data):
    # A confirmed submission counts toward participation even while evaluation is pending.
    scope = select(Assignment.participant_id).join(
        Attempt, Attempt.assignment_id == Assignment.id,
    ).where(Assignment.round_id == round_id)
    data.submitted = set(db.scalars(scope.distinct()))
    data.attempts = db.scalar(select(func.count()).select_from(scope.subquery()))
    return data
