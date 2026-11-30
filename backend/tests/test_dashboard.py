from time import perf_counter
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.models.diagnostic import Assignment, Diagnosis
from app.models.sessions import Participant, RoundMember
from app.repositories.diagnostic import finish_assignment
from app.services.conversation import Conversation
from app.services.dashboard import concept_status, intervention_score
from app.services.sessions import utc_now
from app.schemas.diagnostic import Answer
from app.main import app
from test_diagnostic import client, next_question, response_body, setup
from test_sessions import headers


def dashboard(client, base, teacher):
    return client.get(f"{base}/dashboard", headers=headers(teacher))


def test_empty_dashboard_roles_and_round_scope(client):
    base, teacher, (student,) = setup(client)
    unrelated, another_teacher, _ = setup(client)
    assert dashboard(client, base, student).status_code == 403
    assert dashboard(client, base, another_teacher).status_code == 403
    assert dashboard(client, unrelated, teacher).status_code == 403
    assert dashboard(client, base.rsplit("/", 1)[0] + "/" + str(uuid4()), teacher).status_code == 404
    result = dashboard(client, base, teacher).json()
    assert result["state"]["provider_mode"] == "KEYLESS"
    assert result["state"]["joined_count"] == 1
    assert all(row["misconception_rate"] is None and row["untested"] == 1 for row in result["concepts"])
    assert result["recommendations"] == []
    assert client.post(f"{base}/intervention", headers=headers(student), json={"minutes": 5}).status_code == 403
    assert client.post(f"{base}/intervention", headers=headers(teacher), json={"minutes": 16}).status_code == 422
    assert client.post(f"{base}/intervention", headers=headers(teacher), json={"minutes": 5}).json()["steps"] == []


def test_dashboard_counts_independent_sql_and_ranked_plan(client):
    base, teacher, _ = setup(client, "avoidance", participants=40)
    round_id = UUID(base.rsplit("/", 1)[-1])
    now = utc_now()
    with Session(engine) as db, db.begin():
        members = list(db.scalars(select(RoundMember).where(RoundMember.round_id == round_id)
                                  .order_by(RoundMember.participant_id)))
        member_ids = [str(member.participant_id) for member in members]
        languages = ("en", "hi", "tanglish")
        for index, member in enumerate(members[:20]):
            participant = db.get(Participant, member.participant_id)
            participant.language = languages[index % len(languages)]
            assignment = Assignment(id=uuid4(), round_id=round_id, participant_id=member.participant_id,
                                    concept_id="slow_start", question_id="slow_start_initial",
                                    current_question_id="slow_start_initial", current_question_text="Test fixture question.",
                                    status="ASSIGNED", followup_count=0, asked_at=now, allocation_reason="BALANCED")
            db.add(assignment)
            db.flush()
            if index < 15:
                member.completed_at = now
            if index < 18:
                outcome = "MISCONCEPTION" if index < 10 else "UNDERSTOOD" if index < 15 else "INSUFFICIENT"
                identifier = "SS_LOSS_ONLY" if index < 8 else "SS_LINEAR" if index < 10 else None
                finish_assignment(db, assignment, now, "COMPLETE", outcome=outcome, misconception=identifier,
                                  evidence=[{"quote": "private fixture evidence"}], method="RULE",
                                  prerequisite_hints=["threshold"] if index < 8 else [])
        # The same participant can support two concepts without being counted twice for the class.
        extra = Assignment(id=uuid4(), round_id=round_id, participant_id=members[0].participant_id,
                           concept_id="threshold", question_id="threshold_initial", current_question_id="threshold_initial",
                           current_question_text="Fixture.", status="ASSIGNED", followup_count=0, asked_at=now,
                           allocation_reason="BALANCED")
        db.add(extra)
        db.flush()
        finish_assignment(db, extra, now, "COMPLETE", outcome="MISCONCEPTION", misconception="THRESHOLD_CAP", method="RULE")
    timings = []
    for _ in range(10):
        start = perf_counter()
        response = dashboard(client, base, teacher)
        timings.append((perf_counter() - start) * 1000)
        assert response.status_code == 200
    data = response.json()
    stats = {row["concept_id"]: row for row in data["concepts"]}
    with Session(engine) as db:
        independent = db.execute(select(Assignment.participant_id, Diagnosis.outcome).outerjoin(
            Diagnosis, Assignment.id == Diagnosis.assignment_id,
        ).where(Assignment.round_id == round_id, Assignment.concept_id == "slow_start")).all()
        assert len({participant for participant, _ in independent}) == stats["slow_start"]["assigned_unique"]
        assert sum(outcome in {"MISCONCEPTION", "UNDERSTOOD"} for _, outcome in independent) == 15
    expected = {"assigned_unique": 20, "assessed_unique": 15, "understood": 5, "misconception": 10,
                "insufficient": 3, "pending": 2, "untested": 20, "misconception_rate": 10 / 15}
    assert {key: stats["slow_start"][key] for key in expected} == expected
    assert stats["threshold"]["prerequisite_support"] == 8 and stats["threshold"]["misconception"] == 1
    assert data["state"]["classified_participant_count"] == 15
    assert data["state"]["completed_count"] == 15
    clusters = {item["misconception_id"]: item for item in data["clusters"]}
    assert clusters["SS_LOSS_ONLY"]["count"] == 8 and clusters["SS_LOSS_ONLY"]["paraphrase"]
    assert clusters["SS_LINEAR"]["count"] == 2 and clusters["SS_LINEAR"]["paraphrase"] is None
    assert not any(field in response.text for field in ("private fixture evidence", "participant_id", "transcript"))
    assert all(identifier not in response.text for identifier in member_ids)

    plan = client.post(f"{base}/intervention", headers=headers(teacher), json={"minutes": 5}).json()
    assert plan["steps"][0]["affected_count"] == 10
    assert sum(item["estimated_minutes"] for item in plan["steps"]) + plan["reassessment_minutes"] == plan["planned_minutes"] <= 5
    assert plan["steps"][0]["score"] == intervention_score(10, plan["steps"][0]["downstream_count"], 2)
    focused = client.post(f"{base}/intervention?concept_id=threshold", headers=headers(teacher), json={"minutes": 5}).json()
    assert focused["steps"][0]["concept_ids"] == ["threshold"]
    assert client.post(f"{base}/end", headers=headers(teacher), json={}).status_code == 200
    closed = dashboard(client, base, teacher).json()
    assert closed["state"]["status"] == "COMPLETE"
    row = next(item for item in closed["concepts"] if item["concept_id"] == "slow_start")
    assert row["pending"] == 0 and row["expired"] == 2 and row["insufficient"] == 3 and row["assessed_unique"] == 15
    assert closed["state"]["supported_clusters"] == 1 and closed["state"]["cluster_count"] == 3
    timings.sort()
    print(f"40-member dashboard, 10 sequential in-process HTTP calls: p50={timings[4]:.1f} ms, max={timings[-1]:.1f} ms")


@pytest.mark.parametrize("text, minutes, ids", [
    ("I have five minutes left. What should I explain again?", 5, []),
    ("What are the main misconceptions?", 5, []),
    ("What should I revisit first?", 5, []),
    ("Give me a three-minute teaching plan.", 3, []),
    ("Focus on the slow-start threshold.", 5, ["threshold"]),
])
def test_scoped_keyless_intervention_commands(client, text, minutes, ids):
    base, teacher, (student,) = setup(client)
    body = {"transcript": text, "code": base.split("/")[-3]}
    assert client.post("/api/v1/teacher/intent", headers=headers(student), json=body).status_code == 403
    result = client.post("/api/v1/teacher/intent", headers=headers(teacher), json=body).json()
    assert result["action"] == "REQUEST_INTERVENTION"
    assert (result["minutes"], result["concept_ids"]) == (minutes, ids)


def test_display_statuses():
    assert concept_status(0, 0, 0, 0) == "Not tested"
    assert concept_status(0, 0, 0, 1) == "Insufficient evidence"
    assert concept_status(0, 0, 1, 0) == "Investigation pending"
    assert concept_status(2, 2, 0, 0) == "Limited classified evidence"
    assert concept_status(10, 2, 0, 0) == "Mostly demonstrated understanding"
    assert concept_status(10, 4, 0, 0) == "Mixed understanding"
    assert concept_status(10, 6, 0, 0) == "High observed misconception rate"



def test_submitted_participation_includes_pending_processing(client):
    base, teacher, (student,) = setup(client)
    item = next_question(client, base, student)
    route = base.split("/")
    Conversation(app.state.session_service).reserve(
        route[-3], UUID(route[-1]), UUID(item["assignment_id"]), student,
        Answer.model_validate(response_body(item, "Cwnd increases exponentially.")), 17,
    )
    state = dashboard(client, base, teacher).json()["state"]
    assert (state["submitted_count"], state["classified_participant_count"],
            state["pending_count"], state["completed_count"]) == (1, 0, 1, 0)
