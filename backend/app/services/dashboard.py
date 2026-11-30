from collections import defaultdict

from sqlalchemy import func, select

from app.models.diagnostic import Assignment, Reflection, SchedulerEvent
from app.schemas.dashboard import (
    AllocationSummary, Cluster, ConceptStats, Dashboard, DashboardState, InterventionPlan, Recommendation,
)
from app.services.allocation import REASONS
from app.services.investigation import include_submissions, read_investigation


EVIDENCE_MINIMUM = 3
MOSTLY_UNDERSTOOD_MAX = 0.25
HIGH_MISCONCEPTION_MIN = 0.60


def concept_status(classified, misconception, pending, insufficient, failed=0):
    if not classified:
        if pending:
            return "Investigation pending"
        if insufficient:
            return "Insufficient evidence"
        return "Checking failed" if failed else "Not tested"
    if classified < EVIDENCE_MINIMUM:
        return "Limited classified evidence"
    rate = misconception / classified
    if rate < MOSTLY_UNDERSTOOD_MAX:
        return "Mostly demonstrated understanding"
    if rate >= HIGH_MISCONCEPTION_MIN:
        return "High observed misconception rate"
    return "Mixed understanding"


def intervention_score(affected, downstream, minutes):
    return affected * (1 + 0.25 * min(4, downstream)) * (0.5 if affected < EVIDENCE_MINIMUM else 1) / max(1, minutes)


def downstream_concepts(pack, roots, focus):
    seen = set(roots)
    while True:
        reached = {edge.dependent for edge in pack.edges if edge.prerequisite in seen and edge.dependent in focus}
        if reached <= seen:
            return seen - set(roots)
        seen.update(reached)


def recommendations(pack, data):
    affected = defaultdict(set)
    for item in pack.misconceptions:
        if item.concept_id in data.concepts:
            affected[item.intervention_id].update(data.concepts[item.concept_id].clusters.get(item.id, ()))
    ranked = []
    for intervention in pack.interventions:
        count = len(affected[intervention.id])
        concepts = [key for key in intervention.concept_ids if key in data.concepts]
        if not count or not concepts:
            continue
        downstream = len(downstream_concepts(pack, concepts, data.concepts))
        ranked.append(Recommendation(
            intervention_id=intervention.id, concept_ids=concepts, explanation=intervention.explanation,
            steps=list(intervention.steps), estimated_minutes=intervention.estimated_minutes,
            affected_count=count, downstream_count=downstream, evidence_factor=0.5 if count < EVIDENCE_MINIMUM else 1,
            score=intervention_score(count, downstream, intervention.estimated_minutes),
            simulation_id=intervention.simulation_id, analogy=intervention.analogy, demonstration=intervention.demonstration,
            reassessment_concept_ids=concepts,
        ))
    for concept in pack.concepts:
        evidence = data.concepts.get(concept.id)
        if evidence is None or not evidence.partial:
            continue
        question = next(q for q in pack.questions if q.concept_id == concept.id and q.kind == "REASSESS")
        ranked.append(Recommendation(
            intervention_id=f"partial_{concept.id}", concept_ids=[concept.id],
            explanation=f"Complete the reasoning for {concept.label}. {concept.required_reasoning[0]}",
            steps=[question.text_by_language["en"]], estimated_minutes=2, affected_count=evidence.partial,
            downstream_count=0, evidence_factor=0.5 if evidence.partial < EVIDENCE_MINIMUM else 1,
            score=intervention_score(evidence.partial, 0, 2), simulation_id=None, reassessment_concept_ids=[concept.id],
        ))
    return sorted(ranked, key=lambda item: (-item.score, item.intervention_id))


def intervention_plan(pack, data, minutes, concept_id=None):
    ranked = [item for item in recommendations(pack, data) if concept_id is None or concept_id in item.concept_ids]
    reserve = int(any(item.estimated_minutes <= minutes - 1 for item in ranked))
    remaining = minutes - reserve
    chosen = []
    for item in ranked:
        if item.estimated_minutes <= remaining:
            chosen.append(item)
            remaining -= item.estimated_minutes
    if chosen:
        message = "Review the selected concepts using the approved activities."
    elif ranked:
        message = "No approved activity fits this time budget."
    else:
        message = "No targeted recommendation yet. More classified responses are needed."
    return InterventionPlan(minutes=minutes, recommendations=ranked, steps=chosen,
                            planned_minutes=minutes - remaining, reassessment_minutes=reserve, message=message)


def dashboard_view(db, round_, state, pack, provider_mode):
    data = include_submissions(db, round_.id, read_investigation(db, round_, pack))
    reflections = list(db.scalars(select(Reflection.evidence).where(
        Reflection.round_id == round_.id, Reflection.transcript.is_not(None),
    )))
    concepts = []
    clusters = []
    catalog = {item.id: item for item in pack.concepts}
    misconceptions = {item.id: item for item in pack.misconceptions}
    for key, evidence in data.concepts.items():
        concepts.append(ConceptStats(
            concept_id=key, assigned_unique=evidence.assigned, assessed_unique=evidence.classified,
            understood=evidence.understood, misconception=evidence.misconception, insufficient=evidence.insufficient,
            partial=evidence.partial, eligible=data.joined,
            pending=evidence.pending, untested=data.joined - evidence.assigned - evidence.reflected_only,
            processing=evidence.processing, failed=evidence.failed, skipped=evidence.skipped, expired=evidence.expired,
            misconception_rate=evidence.misconception / evidence.classified if evidence.classified else None,
            label=catalog[key].label, explanation=catalog[key].description,
            status=("Partial or mixed reasoning" if evidence.partial else
                    concept_status(evidence.classified, evidence.misconception, evidence.pending, evidence.insufficient, evidence.failed)),
            prerequisite_support=evidence.hints,
        ))
        for identifier, people in sorted(evidence.clusters.items()):
            item = misconceptions[identifier]
            count = len(people)
            clusters.append(Cluster(
                concept_id=key, misconception_id=identifier, count=count, classified_denominator=evidence.classified,
                description=item.description, evidence_strength="SUPPORTED" if count >= EVIDENCE_MINIMUM else "LIMITED",
                paraphrase=item.positive_evidence[0] if count >= EVIDENCE_MINIMUM else None,
            ))
    counts = db.execute(select(Assignment.concept_id, SchedulerEvent.reason_code, func.count())
                        .join(Assignment, Assignment.id == SchedulerEvent.assignment_id)
                        .where(SchedulerEvent.round_id == round_.id)
                        .group_by(Assignment.concept_id, SchedulerEvent.reason_code)
                        .order_by(func.max(SchedulerEvent.created_at).desc(), Assignment.concept_id,
                                  SchedulerEvent.reason_code).limit(30))
    summary = [
        AllocationSummary(concept_id=key, reason_code=reason, reason=REASONS.get(reason, "Question assigned."),
                          count=count, pending=data.concepts[key].pending, classified=data.concepts[key].classified)
        for key, reason, count in counts if key in data.concepts
    ]
    in_progress = sum(row.processing for row in concepts) + data.reflection_processing
    failures = sum(row.failed for row in concepts) + data.reflection_failed
    finalizing = round_.status == "COMPLETE" and bool(in_progress)
    narratives = []
    for row in concepts:
        if not row.assessed_unique:
            continue
        outcomes = [(row.understood, "demonstrated understanding"), (row.partial, "showed partial understanding"),
                    (row.misconception, "demonstrated a misconception")]
        observed = [(count, finding) for count, finding in outcomes if count]
        limitation = " Small sample." if row.assessed_unique < EVIDENCE_MINIMUM else ""
        if len(observed) == 1:
            count, finding = observed[0]
            narratives.append(f"{count} of {row.assessed_unique} assessed participants {finding} on {row.label}.{limitation}")
        else:
            breakdown = ", ".join(f"{count} {finding}" for count, finding in observed)
            narratives.append(f"Of {row.assessed_unique} assessed on {row.label}, {breakdown}.{limitation}")
    if not narratives:
        narratives.append("There is no confirmed educational finding yet. Responses may be pending, insufficient, or untested.")
    untested = [row.label for row in concepts if not row.assessed_unique and not row.insufficient]
    if untested:
        narratives.append("No relevant evidence yet for " + ", ".join(untested) + ".")
    if failures:
        narratives.append(f"{failures} response checks could not finish.")
    matrix = []
    if data.joined >= EVIDENCE_MINIMUM:
        matrix = [{"label": f"Participant {index + 1}", **{f"concept:{key}": value for key, value in outcomes.items()}}
                  for index, (_, outcomes) in enumerate(sorted(data.participant_outcomes.items()))]
    return Dashboard(
        state=DashboardState(
            **state.model_dump(), submitted_count=len(data.submitted),
            classified_participant_count=len(data.classified), pending_count=sum(row.pending for row in concepts),
            concepts_with_evidence=sum(row.assessed_unique > 0 for row in concepts),
            supported_clusters=sum(item.evidence_strength == "SUPPORTED" for item in clusters),
            cluster_count=len(clusters), submitted_attempt_count=data.attempts,
            processing_count=in_progress, failed_count=failures, finalizing=finalizing,
            reflection_count=len(reflections), reflections_with_evidence=sum(bool(value) for value in reflections),
            provider_mode=provider_mode,
        ),
        concepts=concepts, clusters=sorted(clusters, key=lambda item: (-item.count, item.concept_id, item.misconception_id)),
        recommendations=recommendations(pack, data), allocation_summary=summary,
        narrative=narratives, evidence_matrix=matrix, review_plan=intervention_plan(pack, data, 5).steps,
        report_status=("FINALIZING" if finalizing else ("READY_WITH_LIMITATIONS" if failures else "READY")
                       if round_.status == "COMPLETE" else "LIVE"),
    )
