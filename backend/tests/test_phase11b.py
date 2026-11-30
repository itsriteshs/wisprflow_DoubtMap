import json
from datetime import timedelta
from time import monotonic, sleep
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import engine
from app.main import app
from app.models.diagnostic import Assignment, Attempt, Reflection
from app.models.sessions import Round, RoundMember
from app.providers.gemini import GeminiReasoner
from app.providers.reasoning import GroqReasoner
from app.schemas.generated import GeneratedLesson
from app.services.generated import save_draft
from app.services.sessions import token_hash, utc_now
from test_diagnostic import client, next_question, response_body, send
from test_sessions import headers, join, token


ACCESS = {"Origin": "http://localhost:3000", "Prefer": "respond-async"}
GOOD = "There is more mass under the same push, so velocity changes more slowly."
WRONG = "The heavier cart accelerates faster under the same force because it has more mass."
PARTIAL = "Force changes motion, but I'm not sure how changing mass affects acceleration."


def curriculum():
    base = dict(
        id="acceleration", label="Acceleration", description="Change in velocity per unit time",
        prerequisite_ids=[], prerequisite_evidence=None,
        initial="Why does a heavier cart accelerate less under the same force?",
        probe="What changes about the velocity each second?",
        reassessment="What happens to acceleration if the mass doubles?",
        rubric="With the same net force, a larger mass has a smaller acceleration.",
        misconception="Greater mass produces greater acceleration under the same net force.",
        misconception_evidence="The response explicitly claims increasing mass increases acceleration for the same force.",
        correction="Keeping net force fixed makes acceleration inversely proportional to mass.",
        example="An empty cart changes speed faster than a loaded cart under the same push.",
    )
    velocity = base | dict(id="velocity", label="Velocity", description="Speed and direction",
                           initial="Can speed stay constant while velocity changes?",
                           probe="What else besides speed matters?", reassessment="Use a circular path to explain velocity.",
                           misconception="Velocity never changes if speed is fixed.",
                           misconception_evidence="The response treats direction as irrelevant to velocity.",
                           correction="Velocity can change if direction changes at constant speed.",
                           rubric="Velocity includes speed and direction.")
    return GeneratedLesson.model_validate(dict(title="Newtonian motion and kinematics", description="Motion reasoning",
                                              concepts=[base, velocity], objectives=["acceleration", "velocity"],
                                              duration_seconds=120, expected_size=2))


def room(client, *, count=2, mode="QUICK", both=False):
    teacher = token("t")
    lesson = curriculum()
    draft = save_draft(token_hash(teacher), lesson, "TEST_FIXTURE", utc_now())
    objectives = lesson.objectives if both else ["acceleration"]
    result = client.post("/api/v1/sessions", json={
        "teacher_token": teacher, "topic_id": draft.topic_id, "draft_revision": draft.revision,
        "objective_ids": objectives, "duration_seconds": 120, "mode": mode,
    })
    assert result.status_code == 200, result.text
    data = result.json()
    code, rid = data["code"], data["round_state"]["round_id"]
    base = f"/api/v1/sessions/{code}/rounds/{rid}"
    students = [token("s") for _ in range(count)]
    for student in students:
        assert join(client, code, student).status_code == 200
    assert client.post(f"{base}/start", headers=headers(teacher), json={}).status_code == 200
    return base, teacher, students


def outcome(text, kind, probe=False, concept="acceleration"):
    quote = text.split(",")[0] if kind == "PARTIALLY_UNDERSTOOD" else text
    return dict(decision="FOLLOWUP" if probe else kind, turn_outcome=kind, evidence=[dict(turn_index=0, quote=quote)],
                misconception_id=f"{concept}_mistake" if kind == "MISCONCEPTION" else None,
                rationale="The confirmed answer supports this finding.",
                followup_question_id=f"{concept}_probe" if probe else None, followup_text=None,
                suspected_prerequisite_ids=[], demonstrated="Force affects motion." if kind != "MISCONCEPTION" else None,
                missing="Explain the effect of mass." if probe else None, tentative=probe,
                educational_explanation="Acceleration equals net force divided by mass.",
                clarification="Compare an empty cart and a loaded cart." if probe else None)


def configure(respond, *, gemini=None, synthesis="off"):
    app.state.voice_service.config = Settings(ai_enabled=True, public_ai_enabled=True,
                                             ai_trusted_origin=ACCESS["Origin"], gemini_diagnostics_enabled=bool(gemini),
                                             classroom_synthesis_provider=synthesis)
    adapters = []
    groq_client = httpx.AsyncClient(base_url="https://fixture.invalid", transport=httpx.MockTransport(respond))
    adapters.append(groq_client)
    app.state.reasoner = GroqReasoner(groq_client, "openai/gpt-oss-20b")
    if gemini:
        api = httpx.AsyncClient(base_url="https://gemini-fixture.invalid", transport=httpx.MockTransport(gemini))
        adapters.append(api)
        app.state.gemini = GeminiReasoner(api, "gemini-fixture")
    return adapters


def groq_json(value):
    return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}]})


def provider_input(request):
    body = json.loads(request.content)
    return json.loads(body["messages"][-1]["content"])


def await_data(read, predicate):
    until = monotonic() + 8
    while monotonic() < until:
        value = read()
        if predicate(value):
            return value
        sleep(.05)
    pytest.fail("Timed out waiting for a durable result")


def submit(client, base, student, question, text, *, consent=False):
    body = response_body(question, text, allow_gemini=consent)
    response = send(client, base, student, question, body, ACCESS)
    assert response.status_code == 202, response.text
    path = f"{base}/assignments/{question['assignment_id']}/attempts/{body['attempt_id']}"
    receipt = await_data(lambda: client.get(path, headers=headers(student)).json(),
                         lambda value: value.get("state") in {"FOLLOWUP", "COMPLETE", "FAILED"})
    return body, receipt


@pytest.mark.parametrize("answers,wanted", [
    ([GOOD, GOOD], (2, 0, 0)), ([WRONG, WRONG], (0, 0, 2)), ([GOOD, WRONG], (1, 0, 1)),
])
def test_public_generated_semantic_analysis_reaches_teacher_and_private_reports(client, answers, wanted):
    calls = []
    def respond(request):
        data = provider_input(request)
        calls.append(data)
        answer = data["turns"][-1]["transcript"]
        return groq_json(outcome(answer, "UNDERSTOOD" if answer == GOOD else "MISCONCEPTION"))

    adapters = configure(respond)
    base, teacher, students = room(client)
    for student, text in zip(students, answers, strict=True):
        q = next_question(client, base, student)
        body, receipt = submit(client, base, student, q, text)
        assert receipt["state"] == "COMPLETE"
        with Session(engine) as db:
            analysis = db.get(Attempt, UUID(body["attempt_id"])).analysis
            assert analysis["provider"] == "GROQ" and analysis["model"] == "openai/gpt-oss-20b"
            assert analysis["question_id"] == q["question_id"] and analysis["attempt_id"] == body["attempt_id"]
            assert analysis["rubric_version"] == 1 and analysis["evidence"][0]["quote"] == text
    assert len(calls) == 2 and calls[0]["approved_topic"] == "Newtonian motion and kinematics"
    assert client.post(f"{base}/end", headers=headers(teacher), json={}).status_code == 200
    report = client.get(f"{base}/dashboard", headers=headers(teacher)).json()
    row = next(item for item in report["concepts"] if item["concept_id"] == "acceleration")
    assert (row["understood"], row["partial"], row["misconception"]) == wanted
    assert row["assessed_unique"] == row["eligible"] == 2
    assert report["report_status"] == "READY" and report["evidence_matrix"] == []
    assert "Small sample" in " ".join(report["narrative"])
    for student, expected in zip(students, answers, strict=True):
        endpoint = f"{base}/student/recap"
        recap = client.get(endpoint, headers=headers(student)).json()
        assert recap["answered_questions"] == 1
        assert next(item for item in recap["concepts"] if item["concept_id"] == "acceleration")["excerpt"] == expected
        assert client.get(endpoint, headers=headers(student)).json() == recap
    assert client.get(f"{base}/student/recap", headers=headers(teacher)).status_code == 403
    for adapter in adapters:
        client.portal.call(adapter.aclose)


def test_partial_turn_survives_skipped_followup_and_lone_answers(client):
    adapters = configure(lambda _: groq_json(outcome(PARTIAL, "PARTIALLY_UNDERSTOOD", probe=True)))
    base, teacher, students = room(client)
    first = next_question(client, base, students[0])
    body, receipt = submit(client, base, students[0], first, PARTIAL)
    assert receipt["state"] == "FOLLOWUP"
    live = client.get(f"{base}/dashboard", headers=headers(teacher)).json()
    assert live["concepts"][0]["partial"] == 1
    for student, question in zip(students, [receipt["assignment"], next_question(client, base, students[1])], strict=True):
        assert client.post(f"{base}/assignments/{question['assignment_id']}/skip", headers=headers(student), json={}).status_code == 200
    assert client.post(f"{base}/end", headers=headers(teacher), json={}).status_code == 200
    report = client.get(f"{base}/dashboard", headers=headers(teacher)).json()
    assert report["concepts"][0]["partial"] == 1 and report["concepts"][0]["skipped"] == 2
    assert report["review_plan"][0]["affected_count"] == 1
    personal = client.get(f"{base}/student/recap", headers=headers(students[0])).json()
    assert personal["concepts"][0]["missing"] == "Explain the effect of mass."
    no_work = client.get(f"{base}/student/recap", headers=headers(students[1])).json()
    assert no_work["answered_questions"] == 0 and no_work["concepts"][0]["status"] == "SKIPPED"
    assert no_work["concepts"][0]["excerpt"] is None
    with Session(engine) as db:
        attempt = db.get(Attempt, UUID(body["attempt_id"]))
        assignment = db.get(Assignment, attempt.assignment_id)
        assert db.get(Round, assignment.round_id).report_snapshot
        assert len(list(db.scalars(select(RoundMember).where(RoundMember.round_id == assignment.round_id,
                          RoundMember.recap_snapshot.is_not(None))))) == 2
    for adapter in adapters:
        client.portal.call(adapter.aclose)


@pytest.mark.parametrize("failure", [429, 504, 200])
def test_gemini_is_used_only_when_consent_allows_a_fallback(client, failure):
    gemini_calls = []
    def gemini(request):
        gemini_calls.append(request)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": json.dumps(outcome(GOOD, "UNDERSTOOD"))},
        ]}}]})
    def groq(_):
        if failure == 200:
            return groq_json(outcome("quotation fabricated by provider", "UNDERSTOOD"))
        return httpx.Response(failure, headers={"Retry-After": "60"})
    adapters = configure(groq, gemini=gemini)
    base, _, students = room(client, count=1)
    q = next_question(client, base, students[0])
    body, reply = submit(client, base, students[0], q, GOOD, consent=True)
    assert reply["state"] == "COMPLETE" and len(gemini_calls) == 1
    with Session(engine) as db:
        stored = db.get(Attempt, UUID(body["attempt_id"]))
        assert stored.analysis["provider"] == "GEMINI"
    for adapter in adapters:
        client.portal.call(adapter.aclose)


def test_generated_reflection_classifies_distinct_concepts_and_automatic_synthesis(client):
    text = f"{GOOD} A car turning can change direction even while the speed stays constant."
    def respond(request):
        data = provider_input(request)
        if "reflection" in data:
            return groq_json({"findings": [
                outcome(GOOD, "UNDERSTOOD") | {"concept_id": "acceleration"},
                outcome("change direction even while the speed stays constant", "UNDERSTOOD", concept="velocity")
                | {"concept_id": "velocity"},
            ]})
        assert data["findings"][0]["assessed"] == 2
        assert "change direction even while the speed stays constant" not in str(data)
        return groq_json({"concept_id": "velocity", "approach": "EXTEND", "action_id": None})
    adapters = configure(respond, synthesis="groq")
    base, teacher, students = room(client, mode="OPEN", both=True)
    for student in students:
        assert client.post(f"{base}/next", headers=headers(student), json={}).json()["state"] == "REFLECTION"
        body = {"submission_id": str(uuid4()), "transcript": text}
        for _ in range(2):
            assert client.post(f"{base}/reflection", headers=headers(student) | ACCESS, json=body).json()["saved"]
    assert client.post(f"{base}/end", headers=headers(teacher), json={}).status_code == 200
    read = lambda: client.get(f"{base}/dashboard", headers=headers(teacher)).json()
    final = await_data(read, lambda value: value.get("synthesis_note") is not None)
    assert "Build on Velocity" in final["synthesis_note"]
    assert all(row["understood"] == row["assessed_unique"] == 2 and row["untested"] == 0 for row in final["concepts"])
    assert final["state"]["classified_participant_count"] == 2
    assert final["state"]["reflections_with_evidence"] == 2
    for student in students:
        recap = client.get(f"{base}/student/recap", headers=headers(student)).json()
        assert recap["reflection_answered"] and recap["answered_questions"] == 0
        assert {item["label"] for item in recap["concepts"] if item["status"] == "UNDERSTOOD"} == {"Acceleration", "Velocity"}
    for adapter in adapters:
        client.portal.call(adapter.aclose)
