import asyncio
from array import array
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from math import pi, sin
from random import Random
from secrets import token_urlsafe
from threading import Event
from uuid import uuid4
import wave

import av
import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from starlette import formparsers
from starlette.requests import Request

from app.api.voice import parse_voice

from app.core.config import Settings
from app.domain.errors import DomainError
from app.main import app
from app.providers.groq import GroqSpeech
from app.schemas.voice import Transcription
from app.services.audio import Audio, MAX_AUDIO_BYTES, validate_audio
from app.services.sessions import SessionService
from app.services.voice import VoiceService
from test_sessions import change, create, join, token


PATH = "/api/v1/voice/transcribe"
OUTPUT = "Fixture transcription for automated tests."


class StubSpeech:
    def __init__(self) -> None:
        self.calls = []
        self.before_return = None

    async def transcribe(self, audio, *, language, vocabulary, timeout):
        self.calls.append((audio.mime_type, language, vocabulary, timeout))
        if self.before_return:
            await self.before_return()
        return Transcription(transcript=OUTPUT, detected_language="english")


@pytest.fixture
def client():
    with TestClient(app) as http:
        yield http


@pytest.fixture
def setup(client):
    provider = StubSpeech()
    invite = token_urlsafe(24)
    config = Settings(
        ai_enabled=True, groq_api_key=SecretStr(token_urlsafe(24)),
        ai_invite_code=SecretStr(invite),
    )
    app.state.voice_service = VoiceService(config, app.state.session_service, provider)
    return client, app.state.voice_service, provider, {"Origin": "http://localhost:3000", "X-Voice-Invite": invite}


def samples(rate, count, amplitude=4000):
    return array("h", (
        int(amplitude * sin(2 * pi * 220 * index / rate)) if (index // (rate // 20)) % 3 else 0
        for index in range(count)
    )).tobytes()


def wav(seconds=0.25, amplitude=4000, signal=None):
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(samples(16_000, int(16_000 * seconds), amplitude) if signal is None else signal)
    return buffer.getvalue()


def encoded_audio(container_name, codec, options=None):
    buffer = BytesIO()
    with av.open(buffer, "w", format=container_name, options=options or {}) as container:
        stream = container.add_stream(codec, rate=48_000)
        stream.layout = "mono"
        for segment in range(6):
            frame = av.AudioFrame(format="s16", layout="mono", samples=4800)
            frame.sample_rate = 48_000
            frame.planes[0].update(samples(48_000, 4800) if segment >= 2 else bytes(frame.planes[0].buffer_size))
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    return buffer.getvalue()


def upload(client, headers, *, audio=None, mime="audio/wav", auth=None, **fields):
    request_headers = {**headers}
    if auth:
        request_headers["Authorization"] = f"Bearer {auth}"
    return client.post(PATH, headers=request_headers,
        files={"audio": ("client-name-is-ignored.data", wav() if audio is None else audio, mime)},
        data={"purpose": "TEACHER_DRAFT", **fields},
    )


@pytest.mark.parametrize(("clip", "code"), [
    (wav(seconds=0.1), "AUDIO_TOO_SHORT"),
    (wav(amplitude=0), "AUDIO_NO_CLEAR_SPEECH"),
    (wav(amplitude=40), "AUDIO_NO_CLEAR_SPEECH"),
    (wav(signal=array("h", [32767, -32767] * 3200).tobytes()), "AUDIO_CLIPPED"),
    (wav(signal=Random(127).randbytes(12_800)), "AUDIO_NO_CLEAR_SPEECH"),
])
def test_low_quality_audio_is_rejected_without_provider_calls(setup, clip, code):
    client, _, provider, headers = setup
    response = upload(client, headers, audio=clip)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert provider.calls == []


def test_upload_validates_and_closes_in_memory(setup, monkeypatch, caplog):
    client, service, provider, headers = setup
    files = []
    original = formparsers.SpooledTemporaryFile

    def track(*args, **kwargs):
        file = original(*args, **kwargs)
        files.append(file)
        return file

    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", track)
    response = upload(client, headers, language="tanglish")
    assert response.status_code == 200, response.json()
    assert response.json() == {
        "transcript": OUTPUT, "detected_language": "english",
        "uncertainty_flags": [], "requires_confirmation": True,
    }
    assert provider.calls[0][0:2] == ("audio/wav", None)
    assert provider.calls[0][2] == ""
    assert service.verified
    assert client.get("/api/v1/capabilities").json()["stt_verified"] is True
    bad = upload(client, headers, purpose="OTHER")
    assert bad.status_code == 422
    assert files and all(file.closed and not file._rolled for file in files)
    assert OUTPUT not in caplog.text
    assert headers["X-Voice-Invite"] not in caplog.text
    assert service.config.groq_api_key.get_secret_value() not in caplog.text


@pytest.mark.parametrize("media,codec,mime,options", [
    ("webm", "libopus", "audio/webm;codecs=opus", {}),
    ("mp4", "aac", "audio/mp4", {"movflags": "frag_keyframe+empty_moov"}),
])
def test_actual_webm_opus_and_fragmented_mp4_aac_upload(setup, media, codec, mime, options):
    client, _, provider, headers = setup
    data = encoded_audio(media, codec, options)
    response = upload(client, headers, audio=data, mime=mime, language="ta")
    assert response.status_code == 200, response.json()
    assert provider.calls[0][:2] == (mime.partition(";")[0], "ta")


@pytest.mark.parametrize("data,mime,status,error", [
    (b"", "audio/wav", 422, "INVALID_AUDIO"),
    (b"<html>not audio</html>", "audio/wav", 422, "INVALID_AUDIO"),
    (b"RIFF\0\0\0\0WAVE", "audio/wav", 422, "INVALID_AUDIO"),
    (wav(), "audio/mp4", 422, "AUDIO_TYPE_MISMATCH"),
    (wav(21), "audio/wav", 422, "AUDIO_TOO_LONG"),
    (bytes(MAX_AUDIO_BYTES + 1), "audio/wav", 413, "AUDIO_TOO_LARGE"),
    (bytes(MAX_AUDIO_BYTES + 64 * 1024), "audio/wav", 413, "AUDIO_TOO_LARGE"),
])
def test_invalid_audio_is_never_sent(setup, data, mime, status, error):
    client, _, provider, headers = setup
    response = upload(client, headers, audio=data, mime=mime)
    assert response.status_code == status
    assert response.json()["error"]["code"] == error
    assert not provider.calls


def test_chunked_oversized_and_truncated_uploads_close_file(setup, monkeypatch):
    client, service, provider, headers = setup
    files = []
    original = formparsers.SpooledTemporaryFile

    def track(*args, **kwargs):
        file = original(*args, **kwargs)
        files.append(file)
        return file

    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", track)
    upload_headers = {
        **headers, "Content-Type": "multipart/form-data; boundary=local-test",
    }
    start = b"--local-test\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"clip.wav\"\r\nContent-Type: audio/wav\r\n\r\n"
    # TestClient coalesces a request generator into one ASGI message. Drive
    # Starlette's actual request stream here with multiple receive messages.
    oversized = iter([start, *([b"x" * 65_536] * 81)])

    async def receive():
        chunk = next(oversized, None)
        return {"type": "http.request", "body": chunk or b"", "more_body": chunk is not None}

    request = Request({
        "type": "http",
        "headers": [(b"content-type", upload_headers["Content-Type"].encode("ascii"))],
    }, receive)
    with pytest.raises(DomainError) as failure:
        asyncio.run(parse_voice(request, service, None))
    assert failure.value.status == 413
    truncated = client.post(PATH, headers=upload_headers, content=start + wav())
    assert truncated.status_code == 422
    assert len(files) == 2 and all(file.closed and not file._rolled for file in files)
    assert not provider.calls


@pytest.mark.parametrize("mode,status,code", [
    ("disabled", 503, "VOICE_DISABLED"), ("missing", 503, "KEY_NOT_SET"),
    ("guard", 503, "VOICE_GUARD_REQUIRED"), ("invite", 403, "VOICE_INVITE_REQUIRED"),
    ("origin", 403, "VOICE_ORIGIN_DENIED"),
])
def test_provider_access_guards(setup, mode, status, code):
    client, service, provider, headers = setup
    if mode == "disabled":
        service.config.ai_enabled = False
    elif mode == "missing":
        service.config.groq_api_key = SecretStr("")
    elif mode == "guard":
        service.config.ai_invite_code = SecretStr("")
    elif mode == "invite":
        headers.pop("X-Voice-Invite")
    else:
        headers["Origin"] = "https://public.example.invalid"
    response = upload(client, headers)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert not provider.calls


def test_public_flag_cannot_enable_provider_calls_from_an_external_origin(setup):
    client, service, provider, headers = setup
    service.config.public_ai_enabled = True
    assert upload(client, {**headers, "Origin": "http://public.example.invalid"}).status_code == 403
    assert upload(client, {"Origin": "https://public.example.invalid"}).status_code == 403
    assert upload(client, {**headers, "Origin": "https://public.example.invalid"}).status_code == 403
    assert not provider.calls


def test_hosted_origin_is_exact_and_still_requires_the_private_invite(setup):
    client, service, provider, headers = setup
    service.config.ai_trusted_origin = "https://class.up.railway.app"
    origin = service.config.ai_trusted_origin
    assert service.config.public_ai_enabled is False
    for foreign in ("http://localhost:3000", origin + ".invalid", "http://class.up.railway.app", origin + "/join"):
        assert upload(client, {**headers, "Origin": foreign}).status_code == 403
    assert upload(client, {"Origin": origin}).status_code == 403
    assert not provider.calls and not service.budget.per_day
    assert upload(client, {**headers, "Origin": origin}).status_code == 200
    assert len(provider.calls) == 1


def test_public_voice_requires_configured_origin_and_accepts_no_code(setup):
    client, service, provider, headers = setup
    service.config.public_ai_enabled = True
    service.config.ai_trusted_origin = "https://class.up.railway.app"
    origin = service.config.ai_trusted_origin
    assert upload(client, {"Origin": origin}).status_code == 200
    assert upload(client, {"Origin": "https://other.example"}).status_code == 403
    assert len(provider.calls) == 1


def test_invite_failures_are_limited_without_spending_provider_quota(setup):
    client, service, provider, headers = setup
    wrong = {**headers, "X-Voice-Invite": "wrong"}
    for _ in range(12):
        assert upload(client, wrong).status_code == 403
    limited = upload(client, wrong)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "VOICE_INVITE_RATE_LIMIT"
    assert int(limited.headers["Retry-After"]) >= 1
    assert not provider.calls and not service.budget.per_day
    assert upload(client, headers).status_code == 200
    assert len(provider.calls) == 1


def test_optional_tamil_model_preserves_default_and_language_hint(setup):
    client, service, primary, headers = setup
    alternate = type(primary)()
    service.tamil_provider = alternate
    for language in ("en", "hi", "ta", "hinglish", "tanglish"):
        assert upload(client, headers, language=language).status_code == 200
    assert [call[1] for call in primary.calls] == ["en", "hi", None]
    assert [call[1] for call in alternate.calls] == ["ta", None]


def test_scope_uses_existing_session_capabilities_and_deadline(setup):
    client, service, provider, headers = setup
    now = [datetime.now(UTC)]
    sessions = SessionService(app.state.topic_packs, clock=lambda: now[0])
    service.sessions = sessions
    app.state.session_service = sessions
    room, teacher = create(client, duration_seconds=30)
    other, other_teacher = create(client)
    code, round_id = room["code"], room["round_state"]["round_id"]
    student, other_student = token("s"), token("s")
    assert join(client, code, student).status_code == 200
    assert join(client, other["code"], other_student).status_code == 200
    scope = {"code": code, "round_id": round_id, "purpose": "STUDENT_VOICE_CHECK"}

    assert upload(client, headers, purpose="STUDENT_VOICE_CHECK").status_code == 422
    assert upload(client, headers, assignment_id=str(uuid4())).status_code == 422
    assert upload(client, headers, code=code, auth=other_teacher).status_code == 403
    assert upload(client, headers, code=code, auth=student).status_code == 403
    assert upload(client, headers, **scope).status_code == 401
    assert upload(client, headers, auth=teacher, **scope).status_code == 403
    assert upload(client, headers, auth=other_student, **scope).status_code == 403
    assert upload(client, headers, auth=student, **{**scope, "round_id": str(uuid4())}).status_code == 404
    assert upload(client, headers, auth=student, **scope).status_code == 409
    assert not provider.calls

    assert upload(client, headers, auth=teacher, code=code, round_id=round_id).status_code == 200
    assert change(client, code, round_id, teacher, "start").status_code == 200
    now[0] += timedelta(seconds=24)
    assert upload(client, headers, auth=student, **scope, language="hi").status_code == 200
    assert provider.calls[-1][1] == "hi" and provider.calls[-1][3] == 6
    now[0] += timedelta(seconds=7)
    assert upload(client, headers, auth=student, **scope).status_code == 410
    assert len(provider.calls) == 2


def test_late_provider_result_is_discarded(setup):
    client, service, provider, headers = setup
    now = [datetime.now(UTC)]
    sessions = SessionService(app.state.topic_packs, clock=lambda: now[0])
    service.sessions = sessions
    app.state.session_service = sessions
    room, teacher = create(client, duration_seconds=30)
    code, round_id = room["code"], room["round_state"]["round_id"]
    student = token("s")
    assert join(client, code, student).status_code == 200
    assert change(client, code, round_id, teacher, "start").status_code == 200

    async def late():
        now[0] += timedelta(seconds=31)

    provider.before_return = late
    response = upload(client, headers, auth=student, code=code, round_id=round_id, purpose="STUDENT_VOICE_CHECK")
    assert response.status_code == 410
    assert OUTPUT not in response.text
    assert not service.verified


@pytest.mark.parametrize("kind", ["minute", "day"])
def test_request_limits(setup, kind):
    client, service, provider, headers = setup
    setattr(service.config, f"ai_max_requests_per_{kind}", 1)
    assert upload(client, headers).status_code == 200
    response = upload(client, headers)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "VOICE_BUDGET_EXHAUSTED"
    assert int(response.headers["Retry-After"]) >= (59 if kind == "minute" else 86_399)
    assert len(provider.calls) == 1


def test_concurrency_limit_and_slot_release(setup):
    client, service, provider, headers = setup
    entered, release = Event(), Event()
    service.config.ai_max_concurrent = 1

    async def wait():
        entered.set()
        await asyncio.to_thread(release.wait, 4)

    provider.before_return = wait
    with ThreadPoolExecutor() as pool:
        first = pool.submit(upload, client, headers)
        try:
            assert entered.wait(3)
            response = upload(client, headers)
            assert response.status_code == 429
            assert response.json()["error"]["code"] == "VOICE_BUSY"
        finally:
            release.set()
        assert first.result().status_code == 200
    assert upload(client, headers).status_code == 200


def test_total_timeout_releases_slot(setup):
    client, service, provider, headers = setup
    service.config.ai_timeout_seconds = 1

    async def slow():
        await asyncio.sleep(5)

    provider.before_return = slow
    assert upload(client, headers).status_code == 504
    provider.before_return = None
    assert upload(client, headers).status_code == 200


def test_groq_uses_transcription_endpoint_and_observed_metadata():
    data = wav()

    async def handler(request):
        body = await request.aread()
        assert request.url.path == "/openai/v1/audio/transcriptions"
        assert b'filename="clip.wav"' in body and data in body
        assert b'Whisper' not in body
        assert b'whisper-large-v3-turbo' in body and b'verbose_json' in body
        assert b'name="language"' not in body
        return httpx.Response(200, json={"text": "  heard speech  ", "language": "english", "segments": [{
            "no_speech_prob": 0.8, "avg_logprob": -1.2, "compression_ratio": 2.7,
        }]})

    async def exercise():
        async with httpx.AsyncClient(base_url="https://api.groq.com/openai/v1/", transport=httpx.MockTransport(handler)) as http:
            return await GroqSpeech(http, "whisper-large-v3-turbo").transcribe(
                validate_audio(data, "audio/wav"), language=None, vocabulary="cwnd", timeout=2,
            )

    result = asyncio.run(exercise())
    assert result.transcript == "heard speech"
    assert result.uncertainty_flags == ["POSSIBLE_SILENCE", "LOW_SEGMENT_CONFIDENCE", "REPETITION"]
    assert result.requires_confirmation


@pytest.mark.parametrize("status,body,expected,code", [
    (401, {"error":{"message":"provider private content"}}, 503, "PROVIDER_AUTH"),
    (429, {}, 429, "PROVIDER_RATE_LIMIT"),
    (400, {"error":{"code":"model_decommissioned"}}, 503, "PROVIDER_MODEL"),
    (503, {}, 503, "PROVIDER_UNAVAILABLE"),
    (200, {"text":"  "}, 422, "EMPTY_TRANSCRIPT"),
    (200, {"text":123}, 503, "PROVIDER_RESPONSE_INVALID"),
    (None, {}, 504, "PROVIDER_TIMEOUT"),
])
def test_groq_errors_are_safe(status, body, expected, code):
    def handler(request):
        if status is None:
            raise httpx.ReadTimeout("provider private content", request=request)
        return httpx.Response(status, json=body, headers={"Retry-After":"9"})

    async def exercise():
        async with httpx.AsyncClient(base_url="https://api.groq.com/openai/v1/", transport=httpx.MockTransport(handler)) as http:
            await GroqSpeech(http, "whisper-large-v3").transcribe(
                Audio(wav(), "audio/wav", "wav"), language="en", vocabulary="", timeout=1,
            )

    with pytest.raises(DomainError) as failure:
        asyncio.run(exercise())
    assert (failure.value.status, failure.value.code) == (expected, code)
    assert "provider private content" not in str(failure.value)
    if status == 429:
        assert failure.value.headers["Retry-After"] == "9"


def test_provider_retry_after_is_shared_between_callers(setup):
    client, _, provider, headers = setup

    async def limited():
        raise DomainError(429, "PROVIDER_RATE_LIMIT", "Wait or use text.", {"Retry-After": "9"})

    provider.before_return = limited
    assert upload(client, headers).status_code == 429
    provider.before_return = None
    response = upload(client, headers)
    assert response.status_code == 429 and response.headers["Retry-After"] == "9"
    assert len(provider.calls) == 1
