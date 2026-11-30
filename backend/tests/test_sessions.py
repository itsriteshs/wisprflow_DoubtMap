from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from secrets import token_hex
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.main import app
from app.models.sessions import ClassroomSession, Participant, RetiredSessionCode, Round, RoundMember
from app.schemas.topics import TopicPack
from app.services.sessions import SessionService, token_hash
from app.services.topics import load_topic_packs


TOPIC = "tcp_congestion_control"
BASE = "/api/v1/sessions"


def token(role: str) -> str:
    return role + "_" + token_hex(32)


def headers(value: str) -> dict:
    return {"Authorization": f"Bearer {value}"}


def payload(**changes) -> dict:
    return {
        "teacher_token": token("t"), "topic_id": TOPIC, "objective_ids": ["avoidance"],
        "duration_seconds": 120, "expected_size": 3, **changes,
    }


def create(client, **changes):
    body = payload(**changes)
    response = client.post(BASE, json=body)
    assert response.status_code == 200, response.text
    return response.json(), body["teacher_token"]


def join(client, code, credential=None, **changes):
    return client.post(f"{BASE}/{code}/join", json={
        "participant_token": credential or token("s"), "language": "hi", "consent": True, **changes,
    })


def state(client, code, credential, role="teacher"):
    return client.get(f"{BASE}/{code}/{role}/state", headers=headers(credential))


def change(client, code, round_id, credential, action):
    return client.post(f"{BASE}/{code}/rounds/{round_id}/{action}", json={}, headers=headers(credential))


@pytest.fixture
def client():
    with TestClient(app) as http:
        yield http


@pytest.fixture
def clocked(client):
    now = [datetime.now(UTC)]
    service = SessionService(app.state.topic_packs, clock=lambda: now[0])
    app.state.session_service = service
    return client, service, now


def test_full_pack_and_private_content_boundaries(client):
    pack = load_topic_packs()[TOPIC]
    assert len(pack.concepts) == 5
    assert len(pack.questions) == 20
    assert len(pack.misconceptions) == 7
    assert pack.source_refs[0].id == "rfc5681"
    preview = client.get(f"/api/v1/topics/{TOPIC}/preview", params={"objective_ids": "avoidance"}).json()
    assert preview["objective_ids"] == ["avoidance"]
    assert {c["id"] for c in preview["concepts"]} == {"cwnd", "threshold", "slow_start", "avoidance"}
    assert len(preview["edges"]) == 5

    made, teacher = create(client)
    code = made["code"]
    student = token("s")
    registered = join(client, code, student)
    student_state = state(client, code, student, "student")
    assert student_state.status_code == 200
    assert student_state.json()["language"] == "hi"
    assert made["approved_graph"] == preview
    for public in [preview, made, registered.json(), student_state.json(), state(client, code, teacher).json()]:
        clean = {key: value for key, value in public.items() if key != "simulation"}
        if "simulation" in public:
            assert public["simulation"] == {"threshold": 16, "show_misconception": True}
        serialized = str(clean)
        for private in ("required_reasoning", "rubric", "misconception", "token_hash", "pack_snapshot", teacher, student):
            assert private not in serialized
    assert not {"joined_count", "completed_count", "expected_size"} & student_state.json()["round_state"].keys()


@pytest.mark.parametrize("problem,match", [
    ("cycle", "cycle"), ("edge", "prerequisite"), ("source", "source reference"),
    ("question", "follow-up"), ("duplicate", "Duplicate question"), ("misconception", "misconception reference"),
])
def test_topic_validation(problem, match):
    pack = load_topic_packs()[TOPIC].model_dump(mode="json", by_alias=True)
    if problem == "cycle":
        pack["edges"].append({"from": "avoidance", "to": "cwnd", "rationale": "Test", "source_ref": "rfc5681"})
        pack["concepts"][0]["prerequisite_ids"].append("avoidance")
    elif problem == "edge":
        pack["edges"][0]["from"] = "unknown"
    elif problem == "source":
        pack["edges"][0]["source_ref"] = "unknown"
    elif problem == "question":
        pack["questions"][0]["followup_ids"] = ["loss_followup"]
    elif problem == "duplicate":
        pack["questions"].append(pack["questions"][0])
    else:
        pack["questions"][0]["misconception_ids"] = ["CA_DOUBLING"]
    with pytest.raises(ValidationError, match=match):
        TopicPack.model_validate(pack)


def test_creation_idempotency_and_concurrent_retries(client):
    body = payload()
    with ThreadPoolExecutor(max_workers=6) as pool:
        replies = list(pool.map(lambda _: client.post(BASE, json=body), range(6)))
    assert all(reply.status_code == 200 for reply in replies)
    assert len({reply.json()["code"] for reply in replies}) == 1
    assert len({reply.json()["round_state"]["round_id"] for reply in replies}) == 1
    response = client.post(BASE, json={**body, "duration_seconds": 121})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CREATE_CONFLICT"
    with Session(engine) as db:
        record = db.scalar(select(ClassroomSession).where(ClassroomSession.code == replies[0].json()["code"]))
        assert record.teacher_token_hash == token_hash(body["teacher_token"])
        assert record.pack_snapshot["questions"]
        assert record.current_round_id == UUID(replies[0].json()["round_state"]["round_id"])


def test_code_collision_retries(clocked):
    client, service, _ = clocked
    first, _ = create(client)
    candidates = iter([first["code"], "ACTUAL24"])
    service.code_factory = lambda: next(candidates)
    second, _ = create(client)
    assert second["code"] == "ACTUAL24"
    assert first["code"] != second["code"]


@pytest.mark.parametrize("changes,status", [
    ({"duration_seconds": 29}, 422), ({"duration_seconds": 301}, 422),
    ({"duration_seconds": "120"}, 422), ({"objective_ids": ["missing"]}, 400),
    ({"objective_ids": ["loss", "loss"]}, 422), ({"expected_size": 0}, 422),
])
def test_create_rejects_invalid_input(client, changes, status):
    response = client.post(BASE, json=payload(**changes))
    assert response.status_code == status
    assert "request_id" in response.json()


@pytest.mark.parametrize("value", [False, 1, "true", None])
def test_join_requires_explicit_consent(client, value):
    created, teacher = create(client)
    assert join(client, created["code"], consent=value).status_code == 422
    assert state(client, created["code"], teacher).json()["round_state"]["joined_count"] == 0


def test_join_uses_one_persistent_member_per_credential(client):
    created, teacher = create(client)
    code = created["code"]
    student = token("s")
    with ThreadPoolExecutor(max_workers=8) as pool:
        replies = list(pool.map(lambda _: join(client, code, student), range(8)))
    assert all(reply.status_code == 200 for reply in replies)
    participants = {reply.json()["participant_id"] for reply in replies}
    assert len(participants) == 1

    other_students = [token("s") for _ in range(6)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        assert all(reply.status_code == 200 for reply in pool.map(lambda key: join(client, code, key), other_students))
    assert state(client, code, teacher).json()["round_state"]["joined_count"] == 7
    assert state(client, code, student, "student").json()["participant_id"] in participants

    with Session(engine) as db:
        record = db.get(Participant, UUID(next(iter(participants))))
        assert record.token_hash == token_hash(student)
        assert record.language == "hi"
        assert db.scalar(select(func.count()).select_from(RoundMember).where(RoundMember.session_id == record.session_id)) == 7


def test_invalid_unknown_and_cross_role_or_session_credentials(client):
    one, teacher = create(client)
    other, other_teacher = create(client)
    code, other_code = one["code"], other["code"]
    round_id = one["round_state"]["round_id"]
    student = token("s")
    assert join(client, code, student).status_code == 200
    assert join(client, "BAD!").status_code == 422
    assert join(client, "ZZZZZZZZ").status_code == 404
    assert state(client, code, "junk").status_code == 401
    assert state(client, code, token("t")).status_code == 401
    assert client.get(f"{BASE}/{code}/teacher/state").status_code == 401
    assert state(client, code, student).status_code == 403
    assert state(client, code, teacher, "student").status_code == 403
    assert state(client, code, other_teacher).status_code == 403
    assert state(client, other_code, student, "student").status_code == 403
    assert join(client, other_code, student).status_code == 403
    assert change(client, code, round_id, student, "start").status_code == 403
    assert change(client, code, round_id, student, "end").status_code == 403
    assert client.delete(f"{BASE}/{code}", headers=headers(student)).status_code == 403
    assert change(client, code, uuid4(), teacher, "start").status_code == 404


def test_start_and_early_end_are_safe_under_concurrent_requests(clocked):
    client, _, now = clocked
    created, teacher = create(client)
    code, round_id = created["code"], created["round_state"]["round_id"]
    assert created["round_state"]["status"] == "LOBBY"
    assert created["round_state"]["deadline_at"] is None
    assert change(client, code, round_id, teacher, "end").status_code == 409
    with ThreadPoolExecutor(max_workers=5) as pool:
        starts = list(pool.map(lambda _: change(client, code, round_id, teacher, "start"), range(5)))
    assert all(response.status_code == 200 for response in starts)
    assert len({response.json()["deadline_at"] for response in starts}) == 1
    assert {response.json()["status"] for response in starts} == {"ACTIVE"}
    assert datetime.fromisoformat(starts[0].json()["deadline_at"]) - now[0] == timedelta(seconds=120)
    student = token("s")
    assert join(client, code, student).status_code == 200

    now[0] += timedelta(seconds=12)
    with ThreadPoolExecutor(max_workers=5) as pool:
        ends = list(pool.map(lambda _: change(client, code, round_id, teacher, "end"), range(5)))
    assert all(response.status_code == 200 for response in ends)
    assert len({response.json()["completed_at"] for response in ends}) == 1
    assert set(response.json()["status"] for response in ends) == {"COMPLETE"}
    assert datetime.fromisoformat(ends[0].json()["deadline_at"]) == now[0]
    assert change(client, code, round_id, teacher, "start").status_code == 409
    assert join(client, code).status_code == 409
    assert join(client, code, student).json()["round_state"]["status"] == "COMPLETE"


def test_housekeeping_expires_round_without_client_and_cascades_expired_data(clocked):
    client, service, now = clocked
    created, teacher = create(client, duration_seconds=30)
    code = created["code"]
    round_id = created["round_state"]["round_id"]
    assert join(client, code).status_code == 200
    started = change(client, code, round_id, teacher, "start").json()
    deadline = datetime.fromisoformat(started["deadline_at"])
    now[0] = deadline + timedelta(seconds=1)
    service.sweep()
    with Session(engine) as db:
        record = db.get(Round, UUID(round_id))
        assert record.status == "COMPLETE"
        assert record.completed_at == deadline
        session_id = record.session_id
    assert change(client, code, round_id, teacher, "start").status_code == 409

    now[0] = deadline + service.retention
    service.sweep()
    assert state(client, code, teacher).status_code == 410
    with Session(engine) as db:
        assert db.get(ClassroomSession, session_id) is None
        assert db.get(Round, UUID(round_id)) is None
        assert db.scalar(select(func.count()).select_from(Participant).where(Participant.session_id == session_id)) == 0
        assert db.scalar(select(func.count()).select_from(RoundMember).where(RoundMember.session_id == session_id)) == 0
        assert db.get(RetiredSessionCode, code) is not None
    now[0] += service.retention
    service.sweep()
    assert state(client, code, teacher).status_code == 404


def test_ordered_deadline_check_prevents_late_start_or_join(clocked):
    client, _, now = clocked
    created, teacher = create(client, duration_seconds=30)
    code, round_id = created["code"], created["round_state"]["round_id"]
    assert change(client, code, round_id, teacher, "start").status_code == 200
    now[0] += timedelta(seconds=31)
    assert join(client, code).status_code == 409
    assert change(client, code, round_id, teacher, "start").status_code == 409
    with Session(engine) as db:
        assert db.get(Round, UUID(round_id)).status == "COMPLETE"


def test_delete_purges_participants_and_reserves_only_code(clocked):
    client, service, _ = clocked
    created, teacher = create(client)
    code = created["code"]
    enrolled = join(client, code).json()
    assert client.delete(f"{BASE}/{code}", headers=headers(teacher)).status_code == 204
    assert state(client, code, teacher).status_code == 410
    assert join(client, code).status_code == 410
    with Session(engine) as db:
        assert db.get(Participant, UUID(enrolled["participant_id"])) is None
        assert db.get(Round, UUID(created["round_state"]["round_id"])) is None
        assert db.get(RetiredSessionCode, code) is not None
    codes = iter([code, "REUSED22"])
    service.code_factory = lambda: next(codes)
    fresh, _ = create(client)
    assert fresh["code"] == "REUSED22"
