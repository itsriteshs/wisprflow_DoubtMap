from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.core.database import engine
from app.main import app
from app.providers.capabilities import provider_status
from app.repositories.foundation import insert_probe, read_probe
from app.schemas.foundation import TopicSummary


@pytest.fixture
def client():
    with TestClient(app) as http_client:
        yield http_client


def test_health_queries_migrated_postgres(client):
    response = client.get("/api/v1/health", headers={"X-Request-ID": "foundation-test"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}
    assert response.headers["X-Request-ID"] == "foundation-test"

    assert engine.dialect.name == "postgresql"
    assert "persistence_probes" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def test_probe_commits_real_row():
    probe_id = uuid4()
    assert read_probe(probe_id) is None
    insert_probe(probe_id)
    assert read_probe(probe_id).created_at.utcoffset().total_seconds() == 0

    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT id FROM persistence_probes WHERE id = :id"), {"id": probe_id}
        ).scalar_one() == probe_id


def test_keyless_capabilities_are_safe(client):
    response = client.get("/api/v1/capabilities")
    assert response.status_code == 200
    assert response.json() == {
        "mode": "KEYLESS",
        "stt": "DISABLED",
        "reasoner": "DISABLED",
        "tts": "CLIENT_DEPENDENT",
        "topic_generation": "UNAVAILABLE",
        "limits": {
            "max_concurrent": 2,
            "max_requests_per_minute": 15,
            "max_requests_per_day": 150,
            "timeout_seconds": 12,
        },
    }


@pytest.mark.parametrize(
    ("key", "reasoner_model", "expected"),
    [
        ("", "configured-model", ("DEGRADED", "KEY_NOT_SET", "KEY_NOT_SET")),
        ("test-only-sentinel", "configured-model", ("FULL", "AVAILABLE", "AVAILABLE")),
        ("test-only-sentinel", "", ("DEGRADED", "AVAILABLE", "UNAVAILABLE")),
    ],
)
def test_provider_configuration_requires_key_and_models(key, reasoner_model, expected):
    config = Settings(
        ai_enabled=True, groq_api_key=SecretStr(key), groq_llm_model=reasoner_model
    )
    status = provider_status(config)
    assert (status.mode, status.stt, status.reasoner) == expected
    assert "test-only-sentinel" not in status.model_dump_json()


def test_database_url_preserves_password_characters():
    config = Settings(postgres_password=SecretStr("test-only:@ /?#%"))
    assert config.database_url.password == "test-only:@ /?#%"
    assert "test-only" not in str(config.database_url)


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_railway_database_url_uses_psycopg_and_preserves_private_credentials(scheme):
    cfg = Settings(DATABASE_URL=f"{scheme}://railway:fixture%40password@postgres.railway.internal:5432/railway")
    url = cfg.database_url
    assert url.drivername == "postgresql+psycopg" and url.host == "postgres.railway.internal"
    assert url.port == 5432 and url.database == "railway" and url.password == "fixture@password"
    assert "fixture@password" not in repr(cfg) and "fixture@password" not in str(url)


def test_hosted_database_url_rejects_a_different_database_driver():
    with pytest.raises(ValueError, match="PostgreSQL"):
        _ = Settings(DATABASE_URL="sqlite:///irrelevant").database_url


def test_topics_expose_only_public_summary(client):
    response = client.get("/api/v1/topics")
    assert response.status_code == 200
    topics = {item["id"]: item for item in response.json()}
    assert set(topics) == {"tcp_congestion_control", "newton_laws_of_motion"}
    topic = topics["tcp_congestion_control"]
    assert set(topic) == {"id", "title", "description", "version", "concepts"}
    assert topic["id"] == "tcp_congestion_control"
    assert {concept["id"] for concept in topic["concepts"]} == {
        "cwnd", "threshold", "slow_start", "loss", "avoidance",
    }
    assert all(set(item) == set(topic) for item in topics.values())
    assert all(set(concept) == {"id", "label"} for item in topics.values() for concept in item["concepts"])

    with pytest.raises(ValidationError, match="Concept IDs must be unique"):
        TopicSummary.model_validate({**topic, "concepts": topic["concepts"] * 2})


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "missing", 404, "NOT_FOUND"),
        ("POST", "health", 405, "METHOD_NOT_ALLOWED"),
    ],
)
def test_uniform_http_errors(client, method, path, status, code):
    response = client.request(method, f"/api/v1/{path}", headers={"X-Request-ID": "invalid id"})
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error", "request_id"}
    assert body["error"]["code"] == code
    assert body["error"]["retryable"] is False
    assert body["request_id"] != "invalid id"
    assert body["request_id"] == response.headers["X-Request-ID"]
