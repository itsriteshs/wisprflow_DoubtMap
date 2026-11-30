import asyncio
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.api.diagnostic import router as diagnostic_router
from app.api.errors import install_error_handlers
from app.api.foundation import router as foundation_router
from app.api.sessions import AdmissionLimits, router as sessions_router
from app.api.intent import router as intent_router
from app.api.voice import router as voice_router
from app.core.config import settings
from app.core.database import engine
from app.providers.groq import GroqSpeech, new_client
from app.providers.reasoning import GroqReasoner
from app.providers.speech import DisabledSpeech
from app.services.voice import VoiceService
from app.services.sessions import SessionService
from app.services.topics import load_topic_packs


logger = logging.getLogger(__name__)


async def session_housekeeping(service: SessionService) -> None:
    while True:
        await asyncio.sleep(2)
        try:
            await asyncio.to_thread(service.sweep)
        except SQLAlchemyError as error:
            logger.warning("Session housekeeping delayed: %s", type(error).__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.topic_packs = load_topic_packs()
    app.state.session_service = SessionService(app.state.topic_packs)
    app.state.admission_limits = AdmissionLimits()
    await asyncio.to_thread(app.state.session_service.sweep)
    worker = asyncio.create_task(session_housekeeping(app.state.session_service))
    key = settings.groq_api_key.get_secret_value().strip()
    groq = new_client(key) if settings.ai_enabled and key else None
    provider = GroqSpeech(groq, settings.groq_stt_model) if groq else DisabledSpeech(
        "VOICE_DISABLED", "Speech-to-text is unavailable. Use text instead."
    )
    tamil_model = settings.groq_stt_tamil_model.strip()
    tamil_provider = GroqSpeech(groq, tamil_model) if groq and tamil_model else None
    app.state.voice_service = VoiceService(settings, app.state.session_service, provider, tamil_provider=tamil_provider)
    app.state.reasoner = GroqReasoner(groq, settings.groq_llm_model) if groq else None
    try:
        yield
    finally:
        if groq:
            await groq.aclose()
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker
        engine.dispose()


app = FastAPI(title="DoubtMap API", version="1.0", lifespan=lifespan, redirect_slashes=False)
install_error_handlers(app)
app.include_router(foundation_router)
app.include_router(sessions_router)
app.include_router(voice_router)
app.include_router(intent_router)
app.include_router(diagnostic_router)
