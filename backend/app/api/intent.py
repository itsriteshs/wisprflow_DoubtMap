import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.sessions import OptionalBearer, Service
from app.domain.errors import DomainError
from app.schemas.intent import IntentRequest, TeacherIntent, TeacherIntentReport, pending
from app.schemas.topics import TopicPack
from app.services.dashboard import recommendations
from app.services.investigation import read_investigation
from app.services.intent import INSTRUCTIONS, SESSION_INSTRUCTIONS, approved_context, basic_intent, validate_intent
from app.services.sessions import invalid_capability
from app.api.generated import owner
from app.services.generated import build_pack, read_draft


router = APIRouter(prefix="/api/v1/teacher", tags=["teacher"])


@router.post("/intent")
async def teacher_intent(
    body: IntentRequest, request: Request, credentials: OptionalBearer, sessions: Service,
) -> TeacherIntentReport:
    status = None
    focus = None
    kind = None
    packs = request.app.state.topic_packs
    if body.code is not None:
        if credentials is None:
            raise invalid_capability()
        status, focus, pack, kind = await run_in_threadpool(sessions.teacher_intent_context, body.code, credentials.credentials)
        packs = {pack.id: pack}
    elif body.draft and body.draft.topic_id and body.draft.topic_id.startswith("generated_"):
        if credentials is None:
            raise invalid_capability()
        proposal = await run_in_threadpool(read_draft, body.draft.topic_id, owner(credentials.credentials), sessions.clock())
        pack = build_pack(proposal.topic_id, proposal.lesson)
        packs = {**packs, pack.id: pack}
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
        method = "BASIC"
    else:
        method = "LLM"
        voice = request.app.state.voice_service
        voice.authorize_access(request.headers.get("Origin", ""), invite, reasoning=True)
        safe_context = body.model_copy(update={"draft": draft})
        with voice.budget.slot():
            voice.budget.reserve()
            try:
                async with asyncio.timeout(voice.timeout(None)):
                    result = await reasoner.extract(
                        TeacherIntent, SESSION_INSTRUCTIONS if body.code else INSTRUCTIONS,
                        approved_context(safe_context, packs, status, kind), concise=body.code is not None,
                    )
                    voice.reasoning_last_success_at = datetime.now(UTC)
            except DomainError as error:
                voice.budget.apply_provider_backoff(error)
                raise
            except TimeoutError as error:
                raise DomainError(504, "REASONING_TIMEOUT", "Command interpretation timed out. Retry or use basic commands.") from error
        if body.code is not None and credentials is not None:
            status, focus, _, kind = await run_in_threadpool(sessions.teacher_intent_context, body.code, credentials.credentials)
    proposal = validate_intent(result, draft, packs, status, focus, kind)
    if body.code is not None and credentials is not None and (
        proposal.action == "START_REASSESSMENT" and not proposal.concept_ids
    ):
        has_target = await run_in_threadpool(has_reassessment_target, sessions, body.code, credentials.credentials)
        if not has_target:
            proposal = pending("CLARIFY", "Name an approved concept for the follow-up check.")
    return TeacherIntentReport(**proposal.model_dump(), method=method)


def has_reassessment_target(sessions, code, token) -> bool:
    with sessions.teacher_round_scope(code, None, token, resolve_deadline=False) as (db, room, round_, _):
        if round_.kind != "INITIAL":
            return False
        pack = TopicPack.model_validate(room.pack_snapshot)
        eligible = {q.concept_id for q in pack.questions if q.kind == "REASSESS"}
        ranked = recommendations(pack, read_investigation(db, round_, pack))
        return any(eligible.intersection(item.reassessment_concept_ids) for item in ranked)
