import asyncio
import json

from fastapi import APIRouter, Query, Request
from pydantic import SecretStr
from starlette.concurrency import run_in_threadpool

from app.api.sessions import Service, Token
from app.domain.errors import DomainError
from app.schemas.foundation import TopicId
from app.schemas.generated import EditGenerated, GeneratedDraft, GeneratedLesson, GenerateDraft
from app.schemas.sessions import validate_capability
from app.services.conversation import PERSONAL_TEXT
from app.services.generated import PROMPT, build_pack, edit_draft, read_draft, save_draft
from app.services.sessions import invalid_capability, token_hash
from app.services.voice import VoiceBudget


router = APIRouter(prefix="/api/v1/teacher/generated-drafts", tags=["teacher draft"])


def owner(token: str) -> str:
    try:
        validate_capability(SecretStr(token), "t_")
    except ValueError as error:
        raise invalid_capability() from error
    return token_hash(token)


@router.post("")
async def generate(body: GenerateDraft, request: Request, token: Token, sessions: Service) -> GeneratedDraft:
    digest = owner(token)
    if not body.share_with_provider:
        raise DomainError(422, "SHARING_REQUIRED", "Confirm that these teaching notes may be sent to the selected provider.")
    request.app.state.admission_limits.check("generation", 12)
    voice = request.app.state.voice_service
    voice.authorize_guard(request.headers.get("Origin", ""), request.headers.get("X-Voice-Invite", ""))
    config = voice.config
    provider = config.topic_generation_provider
    if provider == "gemini":
        generator = request.app.state.gemini
        budget: VoiceBudget = request.app.state.gemini_budget
        timeout, max_tokens = min(24, config.gemini_timeout_seconds), min(6000, config.gemini_max_output_tokens)
    else:
        generator = request.app.state.reasoner
        budget = voice.budget
        timeout, max_tokens = voice.timeout(None), 4000
    if generator is None:
        raise DomainError(503, "GENERATION_UNAVAILABLE", "Topic generation is unavailable. Choose a curated topic.")
    notes = PERSONAL_TEXT.sub("[redacted]", body.notes)
    context = json.dumps({"lesson_description": notes}, ensure_ascii=False)
    try:
        async with asyncio.timeout(timeout):
            with budget.slot():
                options = {"concise": True} if provider == "groq" else {}
                instructions = PROMPT
                for attempt in range(2):
                    budget.reserve()
                    try:
                        lesson = await generator.extract(GeneratedLesson, instructions, context, max_tokens=max_tokens, **options)
                        build_pack("generated_validation", lesson)
                        break
                    except DomainError as error:
                        if attempt or error.code not in {
                            "PROVIDER_RESPONSE_INVALID", "PROVIDER_RESPONSE_TRUNCATED", "GEMINI_INVALID_OUTPUT", "GENERATED_GRAPH_INVALID",
                        }:
                            raise
                        instructions += "\nKeep the proposal compact. Check the prerequisite references, null rationale rules and distinct questions."
    except DomainError as error:
        budget.apply_provider_backoff(error)
        raise
    except TimeoutError as error:
        raise DomainError(504, "GENERATION_TIMEOUT", "Topic generation timed out. Try a shorter description or use a curated topic.") from error
    return await run_in_threadpool(save_draft, digest, lesson, provider, sessions.clock())


@router.get("/{topic_id}")
def draft(topic_id: TopicId, token: Token, sessions: Service, objective_ids: list[TopicId] | None = Query(default=None)) -> GeneratedDraft:
    return read_draft(topic_id, owner(token), sessions.clock(), objective_ids)


@router.put("/{topic_id}")
def update(topic_id: TopicId, body: EditGenerated, token: Token, sessions: Service) -> GeneratedDraft:
    return edit_draft(topic_id, owner(token), body.revision, body.lesson, sessions.clock())
