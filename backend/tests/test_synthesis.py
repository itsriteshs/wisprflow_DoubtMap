import json

import httpx

from app.main import app
from app.providers.gemini import GeminiReasoner
from app.services.synthesis import SynthesisChoice
from test_diagnostic import client, next_question, response_body, send, setup
from test_sessions import headers


ORIGIN = "http://localhost:3000"


def configure(reply):
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        if callable(reply):
            return reply(requests[-1])
        return httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"text": json.dumps(reply)}]},
        }]})

    adapter = httpx.AsyncClient(base_url="https://example.invalid/v1/", transport=httpx.MockTransport(respond))
    app.state.voice_service.config = app.state.voice_service.config.model_copy(update={"gemini_synthesis_enabled": True})
    app.state.gemini = GeminiReasoner(adapter, "gemini-fixture")
    return adapter, requests


def fill(client, base, students):
    for student in students:
        question = next_question(client, base, student)
        text = "It is the maximum possible congestion window. It cannot grow beyond the threshold."
        first = send(client, base, student, question, response_body(question, text)).json()
        if first["state"] == "FOLLOWUP":
            second = first["assignment"]
            assert send(client, base, student, second, response_body(second, text)).json()["state"] == "COMPLETE"


def test_gemini_synthesis_is_scoped_aggregate_validated_and_cached(client):
    base, teacher, students = setup(client, objective="threshold", participants=3)
    endpoint = f"{base}/intervention/synthesis"
    access = headers(teacher) | {"Origin": ORIGIN}
    body = {"minutes": 5}

    def response(payload):
        context = json.loads(payload["contents"][0]["parts"][0]["text"])
        assert context["approved_topic"] == "TCP congestion control"
        assert context["approved_actions"][0]["affected_count"] == 3
        assert "maximum possible congestion window" not in json.dumps(context)
        assert not set(context) & {"participants", "transcript", "evidence"}
        choice = SynthesisChoice(ordered_action_ids=[context["approved_actions"][0]["id"]], opening="EXPLANATION")
        return httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"text": choice.model_dump_json()}]},
        }]})

    adapter, requests = configure(response)
    try:
        assert client.post(endpoint, headers=headers(students[0]) | {"Origin": ORIGIN}, json=body).status_code == 403
        assert client.post(endpoint, headers=access | {"Origin": "https://different.invalid"}, json=body).status_code == 403
        fill(client, base, students[:2])
        assert client.post(endpoint, headers=access, json=body).json()["status"] == "LIMITED"
        assert requests == []
        fill(client, base, students[2:])
        summary = client.post(endpoint, headers=access, json=body)
        assert summary.status_code == 200, summary.text
        assert summary.json()["opening"] == "Start with the central explanation."
        assert summary.json()["actions"][0]["affected_count"] == 3
        assert client.post(endpoint, headers=access, json=body).json() == summary.json()
        assert len(requests) == 1
        assert client.post(f"{base}/intervention", headers=headers(teacher), json=body).json()["steps"][0]["affected_count"] == 3
    finally:
        client.portal.call(adapter.aclose)


def test_gemini_failure_preserves_deterministic_teaching_plan(client):
    base, teacher, students = setup(client, objective="threshold", participants=3)
    fill(client, base, students)
    access = headers(teacher) | {"Origin": ORIGIN}
    body = {"minutes": 5}
    adapter, _ = configure({"ordered_action_ids": ["fabricated_action"], "opening": "CHECK"})
    try:
        denied = client.post(f"{base}/intervention/synthesis", headers=access, json=body)
        assert denied.status_code == 502
        assert denied.json()["error"]["code"] == "GEMINI_INVALID_OUTPUT"
        assert client.post(f"{base}/intervention", headers=access, json=body).json()["steps"]
    finally:
        client.portal.call(adapter.aclose)
