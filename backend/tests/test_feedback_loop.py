from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import engine
from app.models.diagnostic import Assignment
from app.repositories.diagnostic import finish_assignment
from app.services.sessions import utc_now
from test_diagnostic import client, next_question, response_body, send, setup
from test_sessions import headers, join, token


def post(client, base, action, capability, body=None):
    return client.post(f"{base}/{action}", headers=headers(capability), json=body or {})


def get(client, base, action, capability):
    return client.get(f"{base}/{action}", headers=headers(capability))


def paths(base, round_id=None):
    room, initial = base.split("/rounds/")
    return (room, f"{room}/rounds/{round_id or initial}")


def request_body(*concepts):
    return {"operation_id": str(uuid4()), "concept_ids": list(concepts), "duration_seconds": 60}


@pytest.mark.parametrize("value", [7, True, 8.0, "8", None])
def test_simulation_rejects_invalid_threshold_types(client, value):
    base, teacher, _ = setup(client)
    room, _ = paths(base)
    reply = client.patch(f"{room}/simulation", headers=headers(teacher), json={"threshold": value})
    assert reply.status_code == 422


def test_simulation_settings_are_scoped_persisted_and_independent(client):
    base, teacher, (student,) = setup(client)
    another, another_teacher, _ = setup(client)
    room, _ = paths(base)
    other_room, _ = paths(another)
    patch = {"threshold": 8, "show_misconception": False}
    for credential in (student, another_teacher):
        assert client.patch(f"{room}/simulation", headers=headers(credential), json=patch).status_code == 403
    assert client.patch(f"{room}/simulation", headers=headers(teacher), json={}).status_code == 422
    for _ in range(2):
        assert client.patch(f"{room}/simulation", headers=headers(teacher), json=patch).json() == patch
    expected = {"threshold": 32, "show_misconception": False}
    assert client.patch(f"{room}/simulation", headers=headers(teacher), json={"threshold": 32}).json() == expected
    assert get(client, room, "teacher/state", teacher).json()["simulation"] == expected
    assert get(client, other_room, "teacher/state", another_teacher).json()["simulation"]["threshold"] == 16
    assert "simulation" not in get(client, room, "student/state", student).json()


@pytest.mark.parametrize(("phrase", "action", "field", "expected"), [
    ("Open the TCP simulator.", "OPEN_SIMULATION", "threshold", None),
    ("Show me the threshold misconception.", "OPEN_SIMULATION", "concept_ids", ["threshold"]),
    ("Change the threshold to thirty-two.", "UPDATE_SIMULATION", "threshold", 32),
    ("Hide the incorrect behavior.", "UPDATE_SIMULATION", "show_misconception", False),
    ("Show both curves again.", "UPDATE_SIMULATION", "show_misconception", True),
    ("Set the threshold to seven.", "CLARIFY", "threshold", None),
    ("Reassess the slow-start threshold for one minute.", "START_REASSESSMENT", "concept_ids", ["threshold"]),
    ("Test slow start again for two minutes.", "START_REASSESSMENT", "duration_seconds", 120),
    ("Test slow start again for ten minutes.", "CLARIFY", "duration_seconds", None),
    ("Check whether they understand now.", "CLARIFY", "concept_ids", []),
])
def test_keyless_feedback_intents_are_pending(client, phrase, action, field, expected):
    base, teacher, (student,) = setup(client)
    room, _ = paths(base)
    assert post(client, base, "end", teacher).status_code == 200
    payload = {"code": room.rsplit("/", 1)[-1], "transcript": phrase}
    result = post(client, "/api/v1/teacher", "intent", teacher, payload)
    assert result.status_code == 200
    assert result.json()["action"] == action
    assert result.json()[field] == expected
    assert post(client, "/api/v1/teacher", "intent", student, payload).status_code == 403
    state = get(client, room, "teacher/state", teacher).json()
    assert state["round_state"]["kind"] == "INITIAL" and state["simulation"]["threshold"] == 16


def test_reassessment_consent_same_identity_alternate_question_and_history(client):
    base, teacher, (returning, declines) = setup(client, participants=2)
    room, _ = paths(base)
    body = request_body("slow_start", "threshold")
    assert post(client, base, "reassess", teacher, body).status_code == 409
    previous = next_question(client, base, returning)
    assert previous["concept_id"] == "slow_start"
    result = send(client, base, returning, previous, response_body(previous, "It grows exponentially until it reaches the threshold."))
    assert result.json()["state"] == "COMPLETE"
    assert post(client, base, "end", teacher).status_code == 200
    old = get(client, room, "student/state", returning).json()
    assert post(client, base, "reassess", returning, body).status_code == 403
    assert post(client, base, "reassess", teacher, request_body("loss")).status_code == 400
    assert post(client, base, "reassess", teacher, body | {"duration_seconds": 0}).status_code == 422
    with ThreadPoolExecutor(max_workers=3) as pool:
        replies = list(pool.map(lambda _: post(client, base, "reassess", teacher, body), range(3)))
    assert all(reply.status_code == 200 for reply in replies)
    proposal = replies[0].json()
    assert {reply.json()["round_id"] for reply in replies} == {proposal["round_id"]}
    assert proposal["status"] == "LOBBY" and proposal["joined_count"] == 0 and proposal["started_at"] is None
    room, new = paths(base, proposal["round_id"])
    assert post(client, base, "reassess", teacher, body | {"concept_ids": ["threshold", "slow_start"]}).json()["round_id"] == proposal["round_id"]
    assert post(client, base, "reassess", teacher, body | {"duration_seconds": 90}).status_code == 409
    assert post(client, base, "reassess", teacher, request_body("slow_start")).status_code == 409
    assert post(client, new, "reassess", teacher, body).status_code == 409
    assert post(client, base, "next", returning).status_code == 404
    identity = get(client, room, "student/state", returning).json()
    assert (identity["participant_id"], identity["language"]) == (old["participant_id"], old["language"])
    assert not identity["is_round_member"]
    for _ in range(2):
        assert post(client, new, "next", returning).json()["state"] == "LOBBY"
    assert get(client, room, "teacher/state", teacher).json()["round_state"]["joined_count"] == 1
    assert not get(client, room, "student/state", declines).json()["is_round_member"]
    assert post(client, new, "start", returning).status_code == 403
    assert post(client, new, "start", teacher).json()["status"] == "ACTIVE"
    question = next_question(client, new, returning)
    assert question["concept_id"] == previous["concept_id"]
    assert question["question_id"] != previous["question_id"]
    assert question["question_text"] != previous["question_text"]
    result = send(client, new, returning, question, response_body(question, "It grows exponentially until it reaches the threshold."))
    assert result.json()["state"] == "COMPLETE"
    assert get(client, new, "comparison", returning).status_code == 403
    comparison = get(client, new, "comparison", teacher).json()
    assert not comparison["finalized"] and comparison["participation"]["returning_joined"] == 1
    assert next(row for row in comparison["comparison"] if row["concept_id"] == "slow_start")["transitions"]["u_u"] == 1
    assert get(client, base, "dashboard", teacher).json()["state"]["classified_participant_count"] == 1
    assert post(client, new, "end", teacher).json()["status"] == "COMPLETE"
    assert get(client, new, "comparison", teacher).json()["finalized"]


def test_comparison_counts_and_exclusions_from_database(client):
    base, teacher, students = setup(client, participants=16)
    room, _ = paths(base)
    old_id = UUID(base.rsplit("/", 1)[-1])
    ids = [UUID(get(client, room, "student/state", person).json()["participant_id"]) for person in students]

    def evidence(round_id, rows, concept):
        with Session(engine) as db, db.begin():
            for participant, outcome in rows:
                now = utc_now()
                item = Assignment(id=uuid4(), round_id=round_id, participant_id=participant,
                                  concept_id=concept, question_id=f"{concept}_initial",
                                  current_question_id=f"{concept}_initial", current_question_text="Synthetic fixture.",
                                  status="ASSIGNED", followup_count=0, asked_at=now, allocation_reason="BALANCED")
                db.add(item)
                db.flush()
                misconception = ("SS_LOSS_ONLY" if concept == "slow_start" else "THRESHOLD_CAP") if outcome == "MISCONCEPTION" else None
                finish_assignment(db, item, now, "COMPLETE", outcome=outcome, misconception=misconception, method="RULE")

    U, M, I = "UNDERSTOOD", "MISCONCEPTION", "INSUFFICIENT"
    evidence(old_id, zip(ids, [U] * 4 + [M] * 8 + [M, I, U, I]), "slow_start")
    evidence(old_id, [(ids[0], U)], "threshold")
    post(client, base, "end", teacher)
    new = post(client, base, "reassess", teacher, request_body("slow_start", "threshold", "cwnd")).json()
    _, new_path = paths(base, new["round_id"])
    new_id = UUID(new["round_id"])
    for student in students[:12] + students[13:]:
        assert post(client, new_path, "next", student).status_code == 200
    fresh = UUID(join(client, room.rsplit("/", 1)[-1], token("s")).json()["participant_id"])
    post(client, new_path, "start", teacher)
    evidence(new_id, [*zip(ids, [U, U, U, M] + [U] * 7 + [M]), (ids[13], I), (ids[14], I), (fresh, U)], "slow_start")
    evidence(new_id, [(ids[0], M), (ids[15], U)], "threshold")
    post(client, new_path, "end", teacher)
    report = get(client, new_path, "comparison", teacher).json()
    assert report["participation"] == {"initial_joined": 16, "reassessment_joined": 16, "returning_joined": 15, "new_joined": 1}
    result = {row["concept_id"]: row for row in report["comparison"]}
    assert result["slow_start"] == {
        "concept_id": "slow_start", "matched_classified": 12,
        "before_understood": 4, "after_understood": 10, "before_misconception": 8, "after_misconception": 2,
        "transitions": {"u_u": 3, "u_m": 1, "m_u": 7, "m_m": 1}, "delta_percentage_points": 50,
        "insufficient_excluded": 2, "before_only_classified": 2, "after_only_classified": 1,
    }
    assert result["threshold"]["matched_classified"] == 1
    assert result["threshold"]["delta_percentage_points"] == -100
    assert result["cwnd"]["delta_percentage_points"] is None
    assert all(str(identifier) not in str(report) for identifier in ids + [fresh])
