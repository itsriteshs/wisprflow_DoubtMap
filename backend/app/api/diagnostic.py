from uuid import UUID

from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.sessions import Service, Token
from app.domain.errors import DomainError
from app.providers.capabilities import provider_status
from app.schemas.dashboard import Dashboard, InterventionPlan, InterventionRequest
from app.schemas.reassessment import Comparison
from app.services.reassessment import comparison_view
from app.schemas.topics import TopicPack
from app.services.dashboard import dashboard_view, intervention_plan
from app.services.investigation import read_investigation
from app.schemas.diagnostic import Answer, AnswerResult, NextAssignment, ReflectionReceipt, ReflectionSubmission, StudentRecap
from app.schemas.sessions import SessionCode, SessionInput
from app.services.conversation import Conversation
from app.services.reports import finalize_round


router = APIRouter(prefix="/api/v1/sessions/{code}/rounds/{round_id}", tags=["student conversation"])


@router.post("/next", response_model_exclude_none=False)
def next_question(code: SessionCode, round_id: UUID, body: SessionInput, token: Token,
                  sessions: Service) -> NextAssignment:
    return Conversation(sessions).next(code, round_id, token)


@router.post("/assignments/{assignment_id}/answer", responses={202: {"model": AnswerResult}},
             response_model_exclude_none=True)
async def submit_answer(code: SessionCode, round_id: UUID, assignment_id: UUID, body: Answer,
                        request: Request, response: Response, token: Token, sessions: Service) -> AnswerResult:
    voice = request.app.state.voice_service
    reasoner = request.app.state.reasoner
    invite = request.headers.get("X-Voice-Invite", "")
    enabled = voice.reasoning_requested(request.headers.get("Origin", ""), invite, body.basic_checking)
    gemini_allowed = bool(enabled and body.allow_gemini and voice.config.gemini_diagnostics_enabled
                          and request.app.state.gemini is not None)
    if not enabled:
        reasoner = None
    conversation = Conversation(sessions)
    if "respond-async" in request.headers.get("Prefer", "").split(","):
        answer = await run_in_threadpool(conversation.reserve, code, round_id, assignment_id, token, body, 0,
                                         "LLM" if reasoner or gemini_allowed else "RULE", gemini_allowed)
    else:
        answer = await conversation.answer(code, round_id, assignment_id, token, body, reasoner, voice)
    if answer.state == "PROCESSING":
        response.status_code = 202
        response.headers["Retry-After"] = "1"
    return answer


@router.get("/assignments/{assignment_id}/attempts/{attempt_id}", response_model_exclude_none=True)
def answer_receipt(code: SessionCode, round_id: UUID, assignment_id: UUID, attempt_id: UUID,
                   token: Token, sessions: Service) -> AnswerResult:
    return Conversation(sessions).receipt(code, round_id, assignment_id, attempt_id, token)


@router.get("/student/recap")
def student_recap(code: SessionCode, round_id: UUID, token: Token, sessions: Service) -> StudentRecap:
    return Conversation(sessions).recap(code, round_id, token)


@router.post("/reflection")
def reflect(code: SessionCode, round_id: UUID, body: ReflectionSubmission, request: Request, token: Token, sessions: Service) -> ReflectionReceipt:
    voice = request.app.state.voice_service
    enabled = voice.reasoning_requested(request.headers.get("Origin", ""), request.headers.get("X-Voice-Invite", ""))
    allowed = bool(enabled and body.allow_gemini and voice.config.gemini_diagnostics_enabled and request.app.state.gemini)
    return Conversation(sessions).reflect(code, round_id, token, body,
                                           analyze=enabled and bool(request.app.state.reasoner or allowed), gemini_allowed=allowed)


@router.post("/reflection/skip")
def skip_reflection(code: SessionCode, round_id: UUID, body: SessionInput, token: Token, sessions: Service) -> ReflectionReceipt:
    return Conversation(sessions).reflect(code, round_id, token)


@router.post("/assignments/{assignment_id}/skip", response_model_exclude_none=True)
def skip_question(code: SessionCode, round_id: UUID, assignment_id: UUID, body: SessionInput,
                  token: Token, sessions: Service) -> AnswerResult:
    return Conversation(sessions).skip(code, round_id, assignment_id, token)

@router.get("/dashboard", response_model_exclude_none=False)
def dashboard(code: SessionCode, round_id: UUID, request: Request, token: Token, sessions: Service) -> Dashboard:
    with sessions.teacher_round_scope(code, round_id, token, historical=True) as (db, room, round_, now):
        mode = provider_status(request.app.state.voice_service.config).mode
        return finalize_round(db, room, round_, sessions._teacher_round(db, round_, now), mode)


@router.post("/intervention")
def intervention(code: SessionCode, round_id: UUID, body: InterventionRequest, token: Token,
                 sessions: Service, concept_id: str | None = None) -> InterventionPlan:
    with sessions.teacher_round_scope(code, round_id, token, resolve_deadline=False, historical=True) as (db, room, round_, _):
        pack = TopicPack.model_validate(room.pack_snapshot)
        if concept_id is not None and concept_id not in round_.focus_concept_ids:
            raise DomainError(400, "INVALID_FOCUS", "Choose a concept from this assessment.")
        return intervention_plan(pack, read_investigation(db, round_, pack), body.minutes, concept_id)

@router.get("/comparison")
def comparison(code: SessionCode, round_id: UUID, token: Token, sessions: Service) -> Comparison:
    with sessions.teacher_round_scope(code, round_id, token, historical=True) as (db, _, round_, _now):
        return comparison_view(db, round_)
