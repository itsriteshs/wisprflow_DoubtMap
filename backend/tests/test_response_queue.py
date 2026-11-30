import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from time import monotonic, sleep
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import engine
from app.main import app
from app.models.diagnostic import Assignment, Attempt, Diagnosis
from app.models.sessions import RoundMember
from app.services.sessions import SessionService, utc_now
from test_diagnostic import client, completion, next_question, reasoner_fixture, response_body, send, setup, verify
from test_sessions import headers


ASYNC = {"Prefer": "respond-async"}
CORRECT = "Cwnd grows exponentially until it reaches the threshold."


def receipt(client, base, student, question, body):
    return client.get(f"{base}/assignments/{question['assignment_id']}/attempts/{body['attempt_id']}",
                      headers=headers(student))


def settled(client, base, student, question, body):
    end = monotonic() + 10
    while monotonic() < end:
        response = receipt(client, base, student, question, body)
        assert response.status_code == 200
        if response.json()["state"] != "PROCESSING":
            return response.json()
        sleep(0.05)
    pytest.fail("The durable answer did not settle.")


def test_predeadline_job_keeps_running_after_teacher_end(client):
    entered, release = Event(), Event()

    async def respond(_):
        entered.set()
        assert await asyncio.to_thread(release.wait, 5)
        return completion()

    access, transport = reasoner_fixture(respond)
    base, teacher, (student, other) = setup(client, participants=2)
    question = next_question(client, base, student)
    other_question = next_question(client, base, other)
    body = response_body(question, CORRECT)
    assert client.get(f"{base}/student/recap", headers=headers(student)).json()["status"] == "WAITING"
    try:
        assert send(client, base, student, question, body, ASYNC | access).status_code == 202
        assert entered.wait(5)
        assert send(client, base, student, question, body, ASYNC | access).status_code == 202
        assert send(client, base, student, question, body | {"attempt_id": str(uuid4())}, ASYNC).status_code == 409
        assert send(client, base, student, question, body | {"transcript": "changed"}, ASYNC).status_code == 409
        assert receipt(client, base, other, question, body).status_code == 404
        assert client.post(f"{base}/end", headers=headers(teacher), json={}).status_code == 200
        assert client.get(f"{base}/dashboard", headers=headers(teacher)).json()["state"]["finalizing"]
        assert client.get(f"{base}/student/recap", headers=headers(student)).json()["status"] == "FINALIZING"
        late = response_body(other_question, CORRECT)
        assert send(client, base, other, other_question, late, ASYNC).status_code == 410
    finally:
        release.set()
    assert settled(client, base, student, question, body)["participant_complete"] is True
    verify(question, "UNDERSTOOD", method="LLM")
    state = client.get(f"{base}/dashboard", headers=headers(teacher)).json()["state"]
    assert state["completed_count"] == 1 and state["submitted_attempt_count"] == 1 and not state["finalizing"]
    for person, outcome in [(student, "UNDERSTOOD"), (other, "UNTESTED")]:
        recap = client.get(f"{base}/student/recap", headers=headers(person)).json()
        assert {item["status"] for item in recap["concepts"] if item["concept_id"] == "slow_start"} == {outcome}
    assert client.get(f"{base}/student/recap", headers=headers(teacher)).status_code == 403
    client.portal.call(transport.aclose)


def test_rejected_analysis_is_operational_failure(client):
    access, transport = reasoner_fixture(lambda _: completion(evidence=[{"turn_index": 0, "quote": "fiction"}]))
    base, teacher, (student,) = setup(client)
    question = next_question(client, base, student)
    body = response_body(question, CORRECT)
    assert send(client, base, student, question, body, ASYNC | access).status_code == 202
    result = settled(client, base, student, question, body)
    assert result["state"] == "FAILED"
    with Session(engine) as db:
        assert db.get(Diagnosis, UUID(question["assignment_id"])) is None
        attempt = db.get(Attempt, UUID(body["attempt_id"]))
        assert attempt.state == "FAILED" and attempt.transcript == CORRECT
    dashboard = client.get(f"{base}/dashboard", headers=headers(teacher)).json()
    assert dashboard["state"]["failed_count"] == 1
    assert all(row["insufficient"] == 0 for row in dashboard["concepts"])
    client.portal.call(transport.aclose)


@pytest.mark.parametrize("size", [1, 2, 10, 30])
def test_bounded_keyless_queue_and_terminal_member(client, size):
    base, teacher, students = setup(client, participants=size)
    questions = [next_question(client, base, student) for student in students]
    bodies = [response_body(question, "I'm not sure.") for question in questions]
    started = monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(send, client, base, student, question, body, ASYNC)
                   for student, question, body in zip(students, questions, bodies)]
        for future in futures:
            assert future.result(timeout=10).status_code == 202
    latencies = []
    for student, question, body in zip(students, questions, bodies):
        assert settled(client, base, student, question, body)["state"] in {"COMPLETE", "FOLLOWUP"}
        latencies.append(monotonic() - started)
    latencies.sort()
    print(f"{size} concurrent fixture participants: observed receipt p50={latencies[(size - 1) // 2]:.3f}s max={latencies[-1]:.3f}s")
    state = client.get(f"{base}/dashboard", headers=headers(teacher)).json()["state"]
    assert state["submitted_count"] == state["submitted_attempt_count"] == size
    assert state["failed_count"] == state["processing_count"] == 0


def test_terminal_member_completion_needs_no_next_poll(client):
    base, _, (student,) = setup(client, objective="avoidance")
    first = next_question(client, base, student)
    assert client.post(f"{base}/assignments/{first['assignment_id']}/skip", headers=headers(student), json={}).status_code == 200
    question = next_question(client, base, student)
    body = response_body(question, "I don't know.")
    assert send(client, base, student, question, body, ASYNC).status_code == 202
    result = settled(client, base, student, question, body)
    assert result["state"] in {"COMPLETE", "FOLLOWUP"}
    while result["state"] == "FOLLOWUP":
        question = result["assignment"]
        body = response_body(question, "I don't know.")
        assert send(client, base, student, question, body, ASYNC).status_code == 202
        result = settled(client, base, student, question, body)
    assert result["participant_complete"] is True
    with Session(engine) as db:
        assignment = db.get(Assignment, UUID(question["assignment_id"]))
        assert db.get(RoundMember, (assignment.round_id, assignment.participant_id)).completed_at is not None


def test_job_survives_worker_shutdown_and_reclaims_expired_lease():
    entered = Event()

    async def cancelled(_):
        entered.set()
        await asyncio.Event().wait()

    with TestClient(app) as first:
        access, first_adapter = reasoner_fixture(cancelled)
        base, _, (student,) = setup(first)
        question = next_question(first, base, student)
        body = response_body(question, CORRECT)
        assert send(first, base, student, question, body, ASYNC | access).status_code == 202
        assert entered.wait(5)
        with Session(engine) as db:
            attempt = db.get(Attempt, UUID(body["attempt_id"]))
            assert attempt.state == "PROCESSING" and attempt.lease_nonce is not None
            recovery_time = attempt.lease_expires_at + timedelta(milliseconds=50)
    asyncio.run(first_adapter.aclose())

    with TestClient(app) as second:
        app.state.session_service = SessionService(app.state.topic_packs, clock=lambda: recovery_time)
        _, second_adapter = reasoner_fixture(lambda _: completion())
        try:
            assert settled(second, base, student, question, body)["state"] == "COMPLETE"
            verify(question, "UNDERSTOOD", method="LLM")
        finally:
            second.portal.call(second_adapter.aclose)


def test_round_deadline_rejects_new_input_and_keeps_accepted_work(client):
    now = [utc_now()]
    app.state.session_service = SessionService(app.state.topic_packs, clock=lambda: now[0])
    base, teacher, (student, other) = setup(client, participants=2)
    question = next_question(client, base, student)
    other_question = next_question(client, base, other)
    now[0] += timedelta(seconds=119, milliseconds=999)
    entered, release = Event(), Event()

    async def respond(_):
        entered.set()
        assert await asyncio.to_thread(release.wait, 5)
        return completion()

    access, adapter = reasoner_fixture(respond)
    body = response_body(question, CORRECT)
    try:
        assert send(client, base, student, question, body, ASYNC | access).status_code == 202
        assert entered.wait(5)
        now[0] += timedelta(milliseconds=1)
        assert send(client, base, other, other_question, response_body(other_question, CORRECT), ASYNC).status_code == 410
        assert client.get(f"{base}/dashboard", headers=headers(teacher)).json()["state"]["finalizing"]
    finally:
        release.set()
    assert settled(client, base, student, question, body)["state"] == "COMPLETE"
    verify(question, "UNDERSTOOD", method="LLM")
    client.portal.call(adapter.aclose)
