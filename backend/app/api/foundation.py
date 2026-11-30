from fastapi import APIRouter, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.domain.errors import DomainError
from app.schemas.topics import ApprovedGraph
from app.services.topics import approved_graph, summary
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
    return provider_status(service.config, speech_verified=service.verified)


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
