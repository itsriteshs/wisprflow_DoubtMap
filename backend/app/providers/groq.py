import math
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.domain.errors import DomainError
from app.schemas.voice import Transcription, UncertaintyFlag
from app.services.audio import Audio


GROQ_URL = "https://api.groq.com/openai/v1/"


class Segment(BaseModel):
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    compression_ratio: float | None = None


class GroqTranscript(BaseModel):
    text: str = Field(max_length=8000)
    language: str | None = Field(default=None, max_length=64)
    segments: list[Segment] | None = Field(default=None, max_length=128)


def retry_delay(value: str) -> str:
    try:
        if value.isascii() and value.isdigit() and len(value) <= 9:
            return str(max(1, int(value)))
        seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        return str(max(1, math.ceil(seconds)))
    except (ValueError, TypeError, OverflowError):
        return "30"


def provider_failure(response: httpx.Response) -> DomainError:
    status = response.status_code
    if status in {401, 403}:
        return DomainError(503, "PROVIDER_AUTH", "Groq rejected the configured access. Check the key and account, or use text.")
    if status == 429:
        delay = retry_delay(response.headers.get("retry-after", ""))
        return DomainError(429, "PROVIDER_RATE_LIMIT", "Groq is rate limited. Wait before retrying or use text.", {"Retry-After": delay})
    if status in {400, 404, 422}:
        try:
            provider_code = response.json()["error"]["code"]
        except (KeyError, ValueError, TypeError):
            provider_code = None
        if status == 404 or provider_code in (
            "model_not_found", "model_decommissioned", "model_not_supported",
        ):
            return DomainError(503, "PROVIDER_MODEL", "The configured Groq model is unavailable. Check its model ID.")
        return DomainError(422, "PROVIDER_REJECTED_INPUT", "Groq rejected this input. Record again or use text.")
    if status in {408, 504}:
        return DomainError(504, "PROVIDER_TIMEOUT", "Transcription timed out. Record again or use text.")
    return DomainError(503, "PROVIDER_UNAVAILABLE", "Groq is temporarily unavailable. Try again later or use text.")


def new_client(key: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=GROQ_URL, headers={"Authorization": f"Bearer {key}"},
        follow_redirects=False, trust_env=False, timeout=12,
    )


async def request_groq(client: httpx.AsyncClient, method: str, path: str, **kwargs) -> httpx.Response:
    try:
        response = await client.request(method, path, **kwargs)
    except httpx.TimeoutException as error:
        raise DomainError(504, "PROVIDER_TIMEOUT", "Groq took too long to respond. Try again or use text.") from error
    except httpx.HTTPError as error:
        raise DomainError(503, "PROVIDER_UNAVAILABLE", "Could not reach Groq. Try again or use text.") from error
    if not response.is_success:
        raise provider_failure(response)
    return response


class GroqSpeech:
    def __init__(self, client: httpx.AsyncClient, model: str) -> None:
        self.client = client
        self.model = model

    async def transcribe(
        self, audio: Audio, *, language: str | None, vocabulary: str, timeout: float,
    ) -> Transcription:
        fields = {"model": self.model, "response_format": "verbose_json", "temperature": "0"}
        if vocabulary:
            fields["prompt"] = vocabulary
        if language:
            fields["language"] = language
        response = await request_groq(
            self.client, "POST", "audio/transcriptions", timeout=timeout, data=fields,
            files={"file": (f"clip.{audio.extension}", audio.data, audio.mime_type)},
        )
        try:
            result = GroqTranscript.model_validate_json(response.content)
        except ValidationError as error:
            raise DomainError(503, "PROVIDER_RESPONSE_INVALID", "Groq returned an unreadable transcript. Try again or use text.") from error
        transcript = result.text.strip()
        if not transcript:
            raise DomainError(422, "EMPTY_TRANSCRIPT", "No speech was recognized. Speak clearly and record again.")
        flags: list[UncertaintyFlag] = []
        segments = result.segments or []
        if segments and all(segment.no_speech_prob is not None and segment.no_speech_prob >= 0.6 for segment in segments):
            flags.append("POSSIBLE_SILENCE")
        if any(segment.avg_logprob is not None and segment.avg_logprob < -1.0 for segment in segments):
            flags.append("LOW_SEGMENT_CONFIDENCE")
        if any(segment.compression_ratio is not None and segment.compression_ratio > 2.4 for segment in segments):
            flags.append("REPETITION")
        detected = result.language.strip() if result.language else None
        if detected and not re.fullmatch(r"[A-Za-z][A-Za-z -]{0,31}", detected):
            detected = None
        return Transcription(transcript=transcript, detected_language=detected or None, uncertainty_flags=flags)
