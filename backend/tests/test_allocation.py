from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from time import perf_counter
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.main import app
from app.models.diagnostic import Diagnosis, SchedulerEvent
from app.services.allocation import allocate, priority
from app.services.investigation import ConceptEvidence, Investigation
from app.services.sessions import SessionService, utc_now
from app.services.topics import load_topic_packs
from test_diagnostic import client, next_question, response_body, send, setup
from test_sessions import create, headers, join, token


def event_for(question):
    with Session(engine) as db:
        return db.scalar(select(SchedulerEvent).where(
            SchedulerEvent.assignment_id == UUID(question["assignment_id"])
        ))


def test_30_initial_reservations_are_balanced_and_concurrent(client):
    room, teacher = create(client, objective_ids=["avoidance", "loss"])
    room_code = room["code"]
    base = f"/api/v1/sessions/{room_code}/rounds/{room['round_state']['round_id']}"
    students = [token("s") for _ in range(30)]
    for student in students:
        assert join(client, room_code, student).status_code == 200
    assert client.post(f"{base}/start", headers=headers(teacher), json={}).status_code == 200

    def reserve(student):
        start = perf_counter()
        item = next_question(client, base, student)
        return item, (perf_counter() - start) * 1000

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(reserve, students + [students[0]]))
    counts = Counter(item["concept_id"] for item, _ in results[:30])
    assert set(counts.values()) == {6}
    assert results[0][0]["assignment_id"] == results[-1][0]["assignment_id"]
    assert event_for(results[0][0]).reason_code == "BALANCED"
    timings = sorted(elapsed for _, elapsed in results[:30])
    print(f"30 concurrent scheduler calls at eight workers: p50={timings[14]:.1f} ms, p95={timings[28]:.1f} ms")


def counterfactual(client, hinted):
    base, _, students = setup(client, participants=6)
    initial = [next_question(client, base, student) for student in students]
    slow_start = [(student, item) for student, item in zip(students, initial) if item["concept_id"] == "slow_start"]
    assert len(slow_start) == 2
    for student, item in slow_start:
        opening = response_body(item, "It doubles until packet loss happens.")
        probe = send(client, base, student, item, opening).json()["assignment"]
        assert next_question(client, base, student)["question_id"] == probe["question_id"]
        followup = "It continues doubling even after the threshold." if hinted else "It continues doubling."
        body = response_body(probe, followup)
        result = send(client, base, student, probe, body)
        assert result.json()["state"] == "COMPLETE"
        assert send(client, base, student, probe, body).json() == result.json()
        with Session(engine) as db:
            item_row = db.get(Diagnosis, UUID(item["assignment_id"]))
            assert item_row.outcome == "MISCONCEPTION"
            assert item_row.suspected_prerequisite_ids == (["threshold"] if hinted else [])
    student, original = slow_start[0]
    decision = next_question(client, base, student)
    assert decision["concept_id"] != original["concept_id"]
    event = event_for(decision)
    assert event.score_components["pending"] == 2
    code = base.split("/")[-3]
    newcomer = token("s")
    assert join(client, code, newcomer).status_code == 200
    verify_question = next_question(client, base, newcomer)
    verify_event = event_for(verify_question)
    assert verify_event.reason_code == "VERIFY"
    assert verify_question["concept_id"] == "slow_start" and verify_question["question_id"] == "slow_start_followup"
    assert next_question(client, base, student)["assignment_id"] == decision["assignment_id"]
    return decision["concept_id"], event.reason_code, event.score_components


def test_actual_answers_change_selection_and_independent_verification(client):
    baseline = counterfactual(client, False)
    raised = counterfactual(client, True)
    assert baseline[:2] == ("cwnd", "COVERAGE")
    assert raised[:2] == ("threshold", "PREREQUISITE")
    assert baseline[2]["score"] == pytest.approx(0)
    assert raised[2]["score"] == pytest.approx(4 / 3)
    assert raised[2]["prereq"] == pytest.approx(2 / 3)
    print(f"counterfactual without hints {baseline}; with hints {raised}")


def test_priority_components_and_coverage_override():
    from uuid import uuid4
    first, second = uuid4(), uuid4()
    mixed = ConceptEvidence(assigned=3, understood=1, misconception=1, insufficient=1,
                            clusters={"known": {first}}, hint_sources={"a": {first}, "b": {first, second}})
    assert priority(mixed).conflict == 1
    assert priority(mixed).prereq == pytest.approx(2 / 3)
    assert priority(mixed).verify == 1
    mixed.pending = 2
    assert priority(mixed).score < 3 * (1 / 3) + 1.5 + 2 * (2 / 3) + 1.5
    assert priority(ConceptEvidence(understood=1, insufficient=4)).conflict == 0
    pack = load_topic_packs()["tcp_congestion_control"]
    data = Investigation({"slow_start": mixed, "threshold": ConceptEvidence()}, 5, 0, set(), {first}, set())
    assert allocate(data, pack.questions, []).initial.concept_id == "threshold"
    data.concepts = {"slow_start": ConceptEvidence(assigned=6, understood=6)}
    assert allocate(data, pack.questions, []) is None


def test_time_cutoff(client):
    now = [utc_now()]
    app.state.session_service = SessionService(app.state.topic_packs, clock=lambda: now[0])
    base, _, (student,) = setup(client)
    now[0] += timedelta(seconds=106)
    assert next_question(client, base, student) is None
