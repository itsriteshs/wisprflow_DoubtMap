from dataclasses import dataclass

from app.schemas.topics import Question
from app.services.investigation import ConceptEvidence, Investigation


MAX_CONCEPTS = 2
SUFFICIENT_CLASSIFIED = 6
REASONS = {"MATCHED": "An alternate question checks a previously classified concept.",
           "CONFLICT": "Conflicting classified responses need further investigation.",
           "PREREQUISITE": "Independent downstream diagnoses suggest a possible prerequisite gap.",
           "VERIFY": "An emerging misconception needs independent verification.",
           "COVERAGE": "This concept needs more classroom coverage.",
           "BALANCED": "Initial questions are being distributed evenly."}


@dataclass(frozen=True)
class Priority:
    coverage: float
    conflict: float
    prereq: float
    verify: float
    pending_penalty: float

    @property
    def score(self):
        return 3 * self.coverage + 1.5 * self.conflict + 2 * self.prereq + 1.5 * self.verify - 1.5 * self.pending_penalty


def priority(evidence: ConceptEvidence) -> Priority:
    return Priority(
        1 / (1 + evidence.classified + evidence.pending),
        float(bool(evidence.understood and evidence.misconception and evidence.classified < SUFFICIENT_CLASSIFIED)),
        min(1, evidence.hints / 3),
        float(bool(evidence.emerging)),
        min(1, evidence.pending / 3),
    )


@dataclass(frozen=True)
class Allocation:
    initial: Question
    question: Question
    reason: str
    mode: str
    components: Priority
    counts: ConceptEvidence

    def event(self):
        return {
            **vars(self.components), "score": self.components.score, "mode": self.mode,
            "concept_id": self.question.concept_id, "question_id": self.question.id,
            "assigned": self.counts.assigned, "classified": self.counts.classified,
            "pending": self.counts.pending, "prerequisite_support": self.counts.hints,
        }


def allocate(data: Investigation, questions: tuple[Question, ...], objectives: list[str], *,
             max_concepts: int = MAX_CONCEPTS) -> Allocation | None:
    eligible = {concept: evidence for concept, evidence in data.concepts.items() if concept not in data.seen}
    if not eligible or len(data.seen) >= max_concepts:
        return None

    components = {concept: priority(evidence) for concept, evidence in eligible.items()}
    if not data.classified:
        concept = min(eligible, key=lambda key: (eligible[key].assigned, key not in objectives, key))
        reason, mode = "BALANCED", "BALANCED"
    else:
        eligible = {key: item for key, item in eligible.items() if (
            item.classified < SUFFICIENT_CLASSIFIED or components[key].conflict
            or components[key].prereq or components[key].verify
        )}
        if not eligible:
            return None
        uncovered = {key for key, item in eligible.items() if item.assigned == 0}
        concept = min(uncovered or eligible, key=lambda key: (
            -components[key].score, eligible[key].pending, key,
        ))
        score = components[concept]
        weights = {"PREREQUISITE": 2 * score.prereq, "CONFLICT": 1.5 * score.conflict, "VERIFY": 1.5 * score.verify}
        strongest = max(weights, key=weights.__getitem__)
        reason = "COVERAGE" if uncovered or weights[strongest] == 0 else strongest
        mode = "ADAPTIVE"

    initial = min((question for question in questions if question.concept_id == concept and question.kind == "INITIAL"),
                  key=lambda question: question.id)
    question = initial
    if reason == "VERIFY":
        variants = {question.id: question for question in questions if question.id in initial.followup_ids}
        question = next((variants[key] for key in initial.followup_ids
                         if set(variants[key].misconception_ids) & eligible[concept].emerging), initial)
    return Allocation(initial, question, reason, mode, components[concept], eligible[concept])


def allocate_reassessment(data: Investigation, questions: tuple[Question, ...], prior: dict[str, str],
                          matched: set[str]) -> Allocation | None:
    if len(data.seen) >= MAX_CONCEPTS:
        return None
    variants = [q for q in questions if q.kind == "REASSESS" and q.concept_id in data.concepts
                and q.concept_id not in data.seen and prior.get(q.concept_id) != q.id]
    if not variants:
        return None
    question = min(variants, key=lambda q: (q.concept_id not in matched, data.concepts[q.concept_id].assigned, q.id))
    evidence = data.concepts[question.concept_id]
    reason = "MATCHED" if question.concept_id in matched else "BALANCED"
    return Allocation(question, question, reason, "REASSESS", priority(evidence), evidence)
