import asyncio
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.api.diagnostic import router as diagnostic_router
from app.api.errors import install_error_handlers
from app.api.foundation import router as foundation_router
from app.api.generated import router as generated_router
from app.api.synthesis import router as synthesis_router
from app.api.sessions import AdmissionLimits, router as sessions_router
from app.api.intent import router as intent_router
from app.api.voice import router as voice_router
from app.core.config import settings
from app.core.database import engine
from app.services.conversation import Conversation
from app.services.reflection import ReflectionQueue
from app.services.reports import finalize_ready
from app.services.report_synthesis import process as synthesize_report
from app.providers.capabilities import provider_status
from app.providers.groq import GroqSpeech, new_client
from app.providers.gemini import GeminiReasoner, new_gemini_client
from app.providers.reasoning import GroqReasoner
from app.providers.speech import DisabledSpeech
from app.services.voice import VoiceBudget, VoiceService
from app.services.sessions import SessionService
from app.services.synthesis import SynthesisCache
from app.services.topics import load_topic_packs


logger = logging.getLogger(__name__)


async def session_housekeeping(app: FastAPI) -> None:
    while True:
        await asyncio.sleep(2)
        try:
            service = app.state.session_service
            await asyncio.to_thread(service.sweep)
            await asyncio.to_thread(finalize_ready, service, provider_status(app.state.voice_service.config).mode)
        except SQLAlchemyError as error:
            logger.warning("Session housekeeping delayed: %s", type(error).__name__)


async def response_processing(app: FastAPI) -> None:
    while True:
        try:
            if await Conversation(app.state.session_service).process_one(
                app.state.reasoner, app.state.voice_service, app.state.gemini, app.state.gemini_budget,
            ):
                continue
            if await ReflectionQueue(app.state.session_service).process(
                app.state.reasoner, app.state.voice_service, app.state.gemini, app.state.gemini_budget,
            ):
                continue
        except SQLAlchemyError as error:
            logger.warning("Response worker delayed: %s", type(error).__name__)
        except Exception as error:
            logger.error("Response worker recovery will retry an expired lease: %s", type(error).__name__)
        await asyncio.sleep(0.25)


async def classroom_synthesis(app: FastAPI) -> None:
    while True:
        await asyncio.sleep(2)
        try:
            await synthesize_report(app)
        except Exception as error:
            logger.warning("Classroom synthesis delayed: %s", type(error).__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.topic_packs = load_topic_packs()
    app.state.session_service = SessionService(app.state.topic_packs)
    app.state.admission_limits = AdmissionLimits()
    await asyncio.to_thread(app.state.session_service.sweep)
    worker = asyncio.create_task(session_housekeeping(app))
    key = settings.groq_api_key.get_secret_value().strip()
    groq = new_client(key) if settings.ai_enabled and key else None
    provider = GroqSpeech(groq, settings.groq_stt_model) if groq else DisabledSpeech(
        "VOICE_DISABLED", "Speech-to-text is unavailable. Use text instead."
    )
    tamil_model = settings.groq_stt_tamil_model.strip()
    tamil_provider = GroqSpeech(groq, tamil_model) if groq and tamil_model else None
    app.state.voice_service = VoiceService(settings, app.state.session_service, provider, tamil_provider=tamil_provider)
    app.state.reasoner = GroqReasoner(groq, settings.groq_llm_model) if groq and settings.groq_llm_model else None
    gemini_key = settings.gemini_api_key.get_secret_value().strip()
    gemini = new_gemini_client(gemini_key) if settings.ai_enabled and settings.gemini_enabled and settings.gemini_model and gemini_key else None
    app.state.gemini = GeminiReasoner(gemini, settings.gemini_model) if gemini else None
    app.state.synthesis_cache = SynthesisCache()
    app.state.gemini_budget = VoiceBudget(settings.model_copy(update={
        "ai_max_concurrent": 1, "ai_max_requests_per_minute": settings.gemini_max_requests_per_minute,
        "ai_max_requests_per_day": settings.gemini_max_requests_per_day,
    }))
    processors = [asyncio.create_task(response_processing(app)) for _ in range(min(settings.ai_max_concurrent, 4))]
    summary_worker = asyncio.create_task(classroom_synthesis(app))
    try:
        yield
    finally:
        for task in [worker, summary_worker, *processors]:
            task.cancel()
        for task in [worker, summary_worker, *processors]:
            with suppress(asyncio.CancelledError):
                await task
        if groq:
            await groq.aclose()
        if gemini:
            await gemini.aclose()
        engine.dispose()


app = FastAPI(title="DoubtMap API", version="1.0", lifespan=lifespan, redirect_slashes=False)
install_error_handlers(app)
app.include_router(foundation_router)
app.include_router(sessions_router)
app.include_router(voice_router)
app.include_router(intent_router)
app.include_router(diagnostic_router)
app.include_router(generated_router)
app.include_router(synthesis_router)
