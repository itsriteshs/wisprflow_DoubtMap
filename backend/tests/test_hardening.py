from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.models.diagnostic import Assignment, Attempt, Diagnosis, SchedulerEvent
from app.models.sessions import ClassroomSession, Participant, Round, RoundMember
from app.services.sessions import token_hash
from app.services.topics import load_topic_packs
from test_diagnostic import next_question, response_body, send
from test_sessions import change, client, clocked, create, headers, join, state, token


NEWTON = "newton_laws_of_motion"


def test_tcp_localizations_cover_neutral_probes_and_alternate_questions():
    pack = load_topic_packs()["tcp_congestion_control"]
    for question in pack.questions:
        assert set(question.text_by_language) == {"en", "hi", "ta", "hinglish", "tanglish"}
        assert len(set(question.text_by_language.values())) == 5
    assert any("\u0b80" <= char <= "\u0bff" for char in pack.questions[0].text_by_language["ta"])
    assert any("\u0900" <= char <= "\u097f" for char in pack.questions[0].text_by_language["hi"])


def test_newton_voice_draft_diagnosis_intervention_reassessment_and_retention(clocked):
    http, service, time = clocked
    proposed = http.post("/api/v1/teacher/intent", json={
        "transcript": "I've finished teaching Newton's first law. Check inertia and net force for two minutes.",
    }).json()
    assert proposed["action"] == "CREATE_DRAFT"
    assert proposed["topic_id"] == NEWTON and proposed["concept_ids"] == ["inertia", "net_force"]
    assert proposed["duration_seconds"] == 120
    room, teacher = create(http, topic_id=NEWTON, objective_ids=["inertia"])
    code, old_id = room["code"], room["round_state"]["round_id"]
    assert room["simulation"] is None
    assert room["approved_graph"]["edges"] == [{"from": "net_force", "to": "inertia"}]
    base = f"/api/v1/sessions/{code}"
    old = f"{base}/rounds/{old_id}"
    assert http.patch(f"{base}/simulation", headers=headers(teacher), json={"threshold": 8}).status_code == 400
    student = token("s")
    assert join(http, code, student, language="hi").status_code == 200
    assert change(http, code, old_id, teacher, "start").status_code == 200
    initial = next_question(http, old, student)
    assert initial["question_id"] == "inertia_initial"
    assert initial["language"] == "hi" and initial["question_language"] == "en"
    first = send(http, old, student, initial, response_body(initial, "It needs a continuous force to keep moving."))
    probe = first.json()["assignment"]
    assert probe["question_id"] == "inertia_followup"
    private = "student-example@example.invalid"
    supplied = f"It needs a continuous force to keep moving. Contact {private}."
    assert send(http, old, student, probe, response_body(probe, supplied)).json()["state"] == "COMPLETE"
    dashboard = http.get(f"{old}/dashboard", headers=headers(teacher)).json()
    assert dashboard["clusters"][0]["misconception_id"] == "CONTINUOUS_FORCE_REQUIRED"
    assert dashboard["clusters"][0]["paraphrase"] is None
    assert private not in str(dashboard)
    with Session(engine) as db:
        turns = list(db.scalars(select(Attempt).where(Attempt.assignment_id == UUID(initial["assignment_id"]))))
        assert any("[redacted]" in turn.transcript for turn in turns)
        assert all(private not in turn.transcript for turn in turns)
    plan = http.post(f"{old}/intervention", headers=headers(teacher), json={"minutes": 4}).json()
    assert plan["steps"][0]["intervention_id"] == "review_inertia"
    assert plan["steps"][0]["simulation_id"] is None
    assert change(http, code, old_id, teacher, "end").status_code == 200
    reassess = http.post(f"{old}/reassess", headers=headers(teacher), json={
        "operation_id": str(uuid4()), "concept_ids": ["inertia"], "duration_seconds": 60,
    }).json()
    new_id = reassess["round_id"]
    new = f"{base}/rounds/{new_id}"
    assert http.post(f"{new}/next", headers=headers(student), json={}).json()["state"] == "LOBBY"
    assert change(http, code, new_id, teacher, "start").status_code == 200
    q = next_question(http, new, student)
    assert q["question_id"] == "inertia_reassess" and q["question_text"] != initial["question_text"]
    answer = response_body(q, "It keeps constant velocity because there is zero net force.")
    assert send(http, new, student, q, answer).json()["state"] == "COMPLETE"
    for request in (http.get(f"{new}/comparison", headers=headers(student)),
                    send(http, old, student, probe, response_body(probe, "A late answer."))):
        assert request.status_code in {403, 404}
    report = http.get(f"{new}/comparison", headers=headers(teacher)).json()
    assert report["comparison"][0]["transitions"]["m_u"] == 1
    assert change(http, code, new_id, teacher, "end").status_code == 200
    # Only this synthetic classroom is advanced through the retention boundary.
    time[0] += timedelta(hours=23, minutes=59)
    service.sweep()
    assert state(http, code, teacher).status_code == 200
    time[0] += timedelta(minutes=1)
    service.sweep()
    assert state(http, code, teacher).status_code == 410
    rounds = [UUID(old_id), UUID(new_id)]
    assignments = [UUID(initial["assignment_id"]), UUID(q["assignment_id"])]
    with Session(engine) as db:
        assert db.scalar(select(ClassroomSession.id).where(ClassroomSession.code == code)) is None
        assert not list(db.scalars(select(Round.id).where(Round.id.in_(rounds))))
        assert not list(db.scalars(select(RoundMember.round_id).where(RoundMember.round_id.in_(rounds))))
        assert db.scalar(select(Participant.id).where(Participant.token_hash == token_hash(student))) is None
        assert not list(db.scalars(select(SchedulerEvent.id).where(SchedulerEvent.round_id.in_(rounds))))
        assert not list(db.scalars(select(Assignment.id).where(Assignment.id.in_(assignments))))
        assert not list(db.scalars(select(Attempt.id).where(Attempt.assignment_id.in_(assignments))))
        assert not list(db.scalars(select(Diagnosis.assignment_id).where(Diagnosis.assignment_id.in_(assignments))))
