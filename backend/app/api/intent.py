import asyncio

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.sessions import OptionalBearer, Service
from app.domain.errors import DomainError
from app.schemas.intent import IntentRequest, TeacherIntent
from app.services.intent import INSTRUCTIONS, approved_context, basic_intent, validate_intent
from app.services.sessions import invalid_capability


router = APIRouter(prefix="/api/v1/teacher", tags=["teacher"])


@router.post("/intent")
async def teacher_intent(
    body: IntentRequest, request: Request, credentials: OptionalBearer, sessions: Service,
) -> TeacherIntent:
    status = None
    focus = None
    packs = request.app.state.topic_packs
    if body.code is not None:
        if credentials is None:
            raise invalid_capability()
        status, focus, pack = await run_in_threadpool(sessions.teacher_intent_context, body.code, credentials.credentials)
        packs = {pack.id: pack}
    elif request.headers.get("Authorization") is not None:
        raise invalid_capability()

    request.app.state.admission_limits.check("intent", 60)
    draft = body.draft if body.code is None else None
    if draft and (draft.concept_ids or draft.topic_id):
        pack = packs.get(draft.topic_id)
        unique = set(draft.concept_ids)
        if (pack is None or len(unique) != len(draft.concept_ids)
                or not unique <= {concept.id for concept in pack.concepts}):
            raise DomainError(400, "INVALID_DRAFT", "Choose objectives from the approved topic.")

    invite = request.headers.get("X-Voice-Invite", "")
    reasoner = request.app.state.reasoner
    if reasoner is None or not invite:
        result = basic_intent(body, packs)
    else:
        voice = request.app.state.voice_service
        voice.authorize_access(request.headers.get("Origin", ""), invite, reasoning=True)
        safe_context = body.model_copy(update={"draft": draft})
        with voice.budget.slot():
            voice.budget.reserve()
            try:
                async with asyncio.timeout(voice.timeout(None)):
                    result = await reasoner.extract(TeacherIntent, INSTRUCTIONS, approved_context(safe_context, packs, status))
            except DomainError as error:
                voice.budget.apply_provider_backoff(error)
                raise
            except TimeoutError as error:
                raise DomainError(504, "REASONING_TIMEOUT", "Command interpretation timed out. Retry or use basic commands.") from error
        if body.code is not None and credentials is not None:
            status, focus, _ = await run_in_threadpool(sessions.teacher_intent_context, body.code, credentials.credentials)
    return validate_intent(result, draft, packs, status, focus)
