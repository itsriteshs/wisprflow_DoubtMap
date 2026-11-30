import asyncio
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from hmac import compare_digest
from math import ceil
from time import monotonic
from urllib.parse import urlsplit

from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.domain.errors import DomainError
from app.providers.speech import SpeechProvider
from app.schemas.voice import Transcription, VoiceScope
from app.services.audio import validate_audio
from app.services.sessions import SessionService, invalid_capability


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MONOLINGUAL = {"en", "hi", "ta"}


def voice_access(config: Settings) -> str:
    if config.public_ai_enabled and config.ai_trusted_origin:
        return "PUBLIC"
    return "INVITE_REQUIRED" if len(config.ai_invite_code.get_secret_value().strip()) >= 16 else "GUARD_NOT_CONFIGURED"


def local_origin(origin: str) -> bool:
    try:
        parsed = urlsplit(origin)
        return parsed.scheme in {"https", "http"} and parsed.hostname in LOCAL_HOSTS and not (
            parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
        )
    except ValueError:
        return False


class VoiceBudget:
    """Single-worker rolling limits. Network failures still spend the reserved request."""

    def __init__(self, config: Settings) -> None:
        self.config = config
        self.in_flight = 0
        self.blocked_until = 0.0
        self.per_minute: deque[float] = deque()
        self.per_day: deque[float] = deque()

    @contextmanager
    def slot(self) -> Iterator[None]:
        if self.in_flight >= self.config.ai_max_concurrent:
            raise DomainError(429, "VOICE_BUSY", "Voice is busy. Try again shortly or use text.", {"Retry-After": "2"})
        self.in_flight += 1
        try:
            yield
        finally:
            self.in_flight -= 1

    def reserve(self) -> None:
        now = monotonic()
        if now < self.blocked_until:
            raise DomainError(429, "PROVIDER_RATE_LIMIT", "Groq is rate limited. Wait before retrying or use text.", {
                "Retry-After": str(max(1, ceil(self.blocked_until - now))),
            })
        reset = 0.0
        for entries, span, cap in (
            (self.per_minute, 60, self.config.ai_max_requests_per_minute),
            (self.per_day, 86_400, self.config.ai_max_requests_per_day),
        ):
            while entries and entries[0] <= now - span:
                entries.popleft()
            if len(entries) >= cap:
                reset = max(reset, entries[0] + span - now)
        if reset:
            raise DomainError(429, "VOICE_BUDGET_EXHAUSTED", "The voice request limit has been reached. Wait or use text.", {
                "Retry-After": str(max(1, ceil(reset))),
            })
        self.per_minute.append(now)
        self.per_day.append(now)

    def apply_provider_backoff(self, error: DomainError) -> None:
        if error.code in {"PROVIDER_RATE_LIMIT", "GEMINI_RATE_LIMIT"} and error.headers:
            seconds = int(error.headers["Retry-After"])
            self.blocked_until = max(self.blocked_until, monotonic() + seconds)


class VoiceService:
    def __init__(self, config: Settings, sessions: SessionService, provider: SpeechProvider, *,
                 tamil_provider: SpeechProvider | None = None) -> None:
        self.config = config
        self.sessions = sessions
        self.provider = provider
        self.tamil_provider = tamil_provider
        self.failed_invites: deque[float] = deque()
        self.budget = VoiceBudget(config)
        self.verified = False
        self.stt_last_success_at: datetime | None = None
        self.reasoning_last_success_at: datetime | None = None
        self.analysis_error: str | None = None

    def reasoning_requested(self, origin: str, invite: str, basic: bool = False) -> bool:
        if basic or not self.config.ai_enabled:
            return False
        if not invite and voice_access(self.config) != "PUBLIC":
            return False
        self.authorize_guard(origin, invite)
        return True

    def authorize_access(self, origin: str, invite: str, *, reasoning: bool = False) -> None:
        config = self.config
        if not config.ai_enabled:
            raise DomainError(503, "VOICE_DISABLED", "Speech-to-text is disabled. Use text instead.")
        if not config.groq_api_key.get_secret_value().strip():
            raise DomainError(503, "KEY_NOT_SET", "The speech provider key is missing. Use text instead.")
        if not (config.groq_llm_model if reasoning else config.groq_stt_model).strip():
            raise DomainError(503, "PROVIDER_MODEL", "The requested provider model is unset. Use basic commands or manual controls.")
        self.authorize_guard(origin, invite)

    def authorize_guard(self, origin: str, invite: str) -> None:
        config = self.config
        if not config.ai_enabled:
            raise DomainError(503, "VOICE_DISABLED", "AI features are disabled. Use the manual controls.")
        if voice_access(config) == "GUARD_NOT_CONFIGURED":
            raise DomainError(503, "VOICE_GUARD_REQUIRED", "Voice access is not configured. Use text instead.")
        trusted = origin == config.ai_trusted_origin if config.ai_trusted_origin else local_origin(origin)
        if not trusted:
            raise DomainError(403, "VOICE_ORIGIN_DENIED", "Voice access is restricted to the approved origin.")
        if voice_access(config) == "PUBLIC":
            return
        secret = config.ai_invite_code.get_secret_value().strip()
        if len(invite) <= 256 and compare_digest(invite.encode("utf-8"), secret.encode("utf-8")):
            return
        now = monotonic()
        while self.failed_invites and self.failed_invites[0] <= now - 60:
            self.failed_invites.popleft()
        if len(self.failed_invites) >= 12:
            retry = max(1, ceil(self.failed_invites[0] + 60 - now))
            raise DomainError(429, "VOICE_INVITE_RATE_LIMIT", "Too many invalid access codes. Wait or use text.",
                              {"Retry-After": str(retry)})
        self.failed_invites.append(now)
        raise DomainError(403, "VOICE_INVITE_REQUIRED", "Enter a valid voice access code or use text.")

    async def context(self, scope: VoiceScope, token: str | None) -> tuple[tuple[str, ...], datetime | None]:
        if scope.code is None:
            if token is not None:
                raise invalid_capability()
            return (), None
        if token is None:
            raise invalid_capability()
        if scope.purpose == "STUDENT_ANSWER":
            return await run_in_threadpool(
                self.sessions.assignment_voice_context, scope.code, scope.round_id, scope.assignment_id, token,
            )
        role = "student" if scope.purpose in {"STUDENT_VOICE_CHECK", "STUDENT_REFLECTION"} else "teacher"
        return await run_in_threadpool(self.sessions.voice_context, scope.code, scope.round_id, token, role)

    def timeout(self, deadline: datetime | None) -> float:
        configured = min(25.0, float(self.config.ai_timeout_seconds))
        if deadline is None:
            return configured
        left = (deadline - self.sessions.clock()).total_seconds()
        if left <= 0:
            raise DomainError(410, "ROUND_EXPIRED", "The assessment has ended.")
        return min(configured, left)

    async def transcribe(
        self, scope: VoiceScope, token: str | None, data: bytes, mime: str,
    ) -> Transcription:
        terms, _ = await self.context(scope, token)
        audio = await run_in_threadpool(validate_audio, data, mime)
        _, deadline = await self.context(scope, token)
        budget_time = self.timeout(deadline)
        self.budget.reserve()
        vocabulary = ", ".join(terms)[:240]
        try:
            async with asyncio.timeout(budget_time):
                provider = self.tamil_provider if self.tamil_provider and scope.language in {"ta", "tanglish"} else self.provider
                result = await provider.transcribe(
                    audio, language=scope.language if scope.language in MONOLINGUAL else None,
                    vocabulary=vocabulary, timeout=budget_time,
                )
        except DomainError as error:
            self.budget.apply_provider_backoff(error)
            raise
        except TimeoutError as error:
            self.timeout(deadline)
            raise DomainError(504, "PROVIDER_TIMEOUT", "Transcription timed out. Try again or use text.") from error

        if scope.code:
            await self.context(scope, token)
        self.verified = True
        self.stt_last_success_at = datetime.now(UTC)
        return result
