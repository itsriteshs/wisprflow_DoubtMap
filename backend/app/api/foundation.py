from fastapi import APIRouter, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.domain.errors import DomainError
from app.schemas.topics import ApprovedGraph
from app.services.topics import approved_graph, summary
from app.services.voice import voice_access
from app.providers.capabilities import provider_status
from app.repositories.foundation import check_connection
from app.schemas.foundation import Health, ProviderStatus, TopicSummary


router = APIRouter(prefix="/api/v1", tags=["foundation"])


@router.get("/health", responses={503: {"model": Health, "description": "Database unavailable"}})
def health(response: Response) -> Health:
    try:
        check_connection()
    except SQLAlchemyError:
        response.status_code = 503
        return Health(status="unavailable", db="unavailable")
    return Health(status="ok", db="ok")


@router.get("/capabilities", response_model_exclude_none=True)
def capabilities(request: Request) -> ProviderStatus:
    service = request.app.state.voice_service
    config = service.config
    status = provider_status(config, speech_verified=service.verified)
    use_gemini = config.topic_generation_provider == "gemini"
    generator = request.app.state.gemini if use_gemini else request.app.state.reasoner
    generation = "UNAVAILABLE"
    if config.ai_enabled and generator is not None and voice_access(config) != "GUARD_NOT_CONFIGURED":
        generation = "GEMINI" if use_gemini else "GROQ"
    return status.model_copy(update={"topic_generation": generation,
                                     "gemini_synthesis": True if config.gemini_synthesis_enabled and request.app.state.gemini else None,
                                     "gemini_diagnostics": True if config.gemini_diagnostics_enabled and request.app.state.gemini else None,
                                     "analysis_error": service.analysis_error,
                                     "release_revision": config.doubtmap_release_sha or None,
                                     "voice_access": voice_access(config) if config.ai_enabled else None,
                                     "stt_last_success_at": service.stt_last_success_at,
                                     "reasoning_last_success_at": service.reasoning_last_success_at})


@router.get("/topics")
def topics(request: Request) -> list[TopicSummary]:
    return [summary(pack) for pack in request.app.state.topic_packs.values()]


@router.get("/topics/{topic_id}/preview")
def topic_preview(
    topic_id: str, request: Request, objective_ids: list[str] = Query(default=[]),
) -> ApprovedGraph:
    pack = request.app.state.topic_packs.get(topic_id)
    if pack is None:
        raise DomainError(404, "TOPIC_NOT_FOUND", "This topic is unavailable.")
    try:
        return approved_graph(pack, objective_ids)
    except ValueError as error:
        raise DomainError(400, "INVALID_OBJECTIVES", "Select objectives from the chosen topic.") from error
