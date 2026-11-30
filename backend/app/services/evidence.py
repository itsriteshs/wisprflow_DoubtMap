import re

from app.schemas.diagnostic import DiagnosticResult


PERSONAL_TEXT = re.compile(r"https?://\S+|\b[^\s@]+@[^\s@]+\.[^\s@]+|(?<!\w)\+?\d[\d ()-]{8,}\d(?!\w)", re.I)
SUBSTANTIVE = {"UNDERSTOOD", "MISCONCEPTION", "PARTIALLY_UNDERSTOOD"}


def educational_outcome(output: DiagnosticResult) -> str:
    return output.turn_outcome or (output.decision if output.decision in SUBSTANTIVE else "INSUFFICIENT_EVIDENCE")


def observation(output, context, attempt, assignment, version, method):
    turns = {turn.index: turn for turn in context.turns}
    refs = []
    for span in output.evidence:
        turn = turns[span.turn_index]
        start = turn.transcript.index(span.quote)
        refs.append({"attempt_id": turn.id, "turn_index": turn.index, "start": start,
                     "end": start + len(span.quote), "quote": span.quote})
    feedback = output.model_dump(include={"demonstrated", "missing", "rationale", "educational_explanation", "clarification"})
    return {
        **{key: PERSONAL_TEXT.sub("[redacted]", value) if value else None for key, value in feedback.items()},
        "outcome": educational_outcome(output), "evidence": refs,
        "misconception_id": output.misconception_id, "prerequisite_ids": output.suspected_prerequisite_ids,
        "tentative": bool(output.tentative), "attempt_id": str(attempt.id),
        "question_id": attempt.question_id, "concept_id": assignment.concept_id,
        "provider": output._provider or method, "model": output._model, "rubric_version": version,
    }


def reconciled(observations):
    best = None
    for item in observations:
        if not item:
            continue
        if best is None or (item["outcome"] in SUBSTANTIVE and (
            item["outcome"] != "PARTIALLY_UNDERSTOOD" or best["outcome"] not in SUBSTANTIVE or best["tentative"]
        )):
            best = item
    return best
