"""Isolated Playwright provider fixture. The production image excludes this module."""

from contextlib import asynccontextmanager
import os
from secrets import token_urlsafe

from pydantic import SecretStr

from app.core.config import Settings
from app.main import app
from app.schemas.generated import GeneratedLesson
from app.schemas.voice import Transcription
from app.services.voice import VoiceService
from test_generated import lesson


class BrowserSpeechFixture:
    async def transcribe(self, audio, *, language, vocabulary, timeout):
        assert audio.data and audio.mime_type in {"audio/webm", "audio/mp4", "audio/wav"}
        assert (not vocabulary or "cwnd" in vocabulary) and timeout > 0
        return Transcription(
            transcript="Automated fixture: the congestion window grows.",
            detected_language="english", uncertainty_flags=["LOW_SEGMENT_CONFIDENCE"],
        )


class BrowserDraftFixture:
    async def extract(self, schema, instructions, context, *, max_tokens):
        assert schema is GeneratedLesson and "deadlocks" in context.casefold()
        return GeneratedLesson.model_validate(lesson())


production_lifespan = app.router.lifespan_context


@asynccontextmanager
async def fixture_lifespan(application):
    async with production_lifespan(application):
        invite = os.environ["DOUBTMAP_TEST_INVITE"]
        config = Settings(
            ai_enabled=True, groq_api_key=SecretStr(token_urlsafe(24)),
            ai_invite_code=SecretStr(invite),
            topic_generation_provider="gemini",
        )
        application.state.voice_service = VoiceService(config, application.state.session_service, BrowserSpeechFixture())
        application.state.gemini = BrowserDraftFixture()
        yield


app.router.lifespan_context = fixture_lifespan
