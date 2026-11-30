import asyncio

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.sessions import Service, Token
from app.domain.errors import DomainError
from app.schemas.dashboard import InterventionRequest
from app.schemas.sessions import SessionCode
from app.services.synthesis import PROMPT, SynthesisChoice, SynthesisResult, prepare, result
from app.services.voice import local_origin
from uuid import UUID


router = APIRouter(prefix="/api/v1/sessions/{code}/rounds/{round_id}", tags=["teacher summary"])


@router.post("/intervention/synthesis")
async def synthesis(code: SessionCode, round_id: UUID, body: InterventionRequest,
                    request: Request, token: Token, sessions: Service) -> SynthesisResult:
    data = await run_in_threadpool(prepare, sessions, code, round_id, token, body.minutes)
    config = request.app.state.voice_service.config
    origin = request.headers.get("Origin", "")
    if not (origin == config.ai_trusted_origin if config.ai_trusted_origin else local_origin(origin)):
        raise DomainError(403, "VOICE_ORIGIN_DENIED", "Use the teaching summary from this classroom site.")
    gemini = request.app.state.gemini
    if not config.gemini_synthesis_enabled or gemini is None:
        raise DomainError(503, "GEMINI_UNAVAILABLE", "Gemini is unavailable. The classroom teaching plan is still available.")
    if data is None:
        return SynthesisResult(status="LIMITED")
    cache = request.app.state.synthesis_cache
    key = (code, round_id, data.revision)
    if cached := cache.get(key):
        return cached
    budget = request.app.state.gemini_budget
    try:
        async with asyncio.timeout(min(24, config.gemini_timeout_seconds)):
            with budget.slot():
                budget.reserve()
                choice = await gemini.extract(SynthesisChoice, PROMPT, data.context, max_tokens=600)
    except DomainError as error:
        budget.apply_provider_backoff(error)
        raise
    except TimeoutError as error:
        raise DomainError(504, "GEMINI_TIMEOUT", "Gemini did not respond in time. The teaching plan is still available.") from error
    summary = result(data, choice)
    current = await run_in_threadpool(prepare, sessions, code, round_id, token, body.minutes)
    if current is None or current.revision != data.revision:
        raise DomainError(409, "EVIDENCE_CHANGED", "The classroom evidence changed. Request an updated summary.")
    cache.remember(key, summary)
    return summary
