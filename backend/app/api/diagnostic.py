from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.api.sessions import Service, Token
from app.schemas.diagnostic import Answer, AnswerResult, NextAssignment
from app.schemas.sessions import SessionCode, SessionInput
from app.services.conversation import Conversation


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
    if reasoner is not None and invite:
        voice.authorize_access(request.headers.get("Origin", ""), invite, reasoning=True)
    else:
        reasoner = None
    answer = await Conversation(sessions).answer(code, round_id, assignment_id, token, body, reasoner, voice)
    if answer.state == "PROCESSING":
        response.status_code = 202
        response.headers["Retry-After"] = "1"
    return answer


@router.post("/assignments/{assignment_id}/skip", response_model_exclude_none=True)
def skip_question(code: SessionCode, round_id: UUID, assignment_id: UUID, body: SessionInput,
                  token: Token, sessions: Service) -> AnswerResult:
    return Conversation(sessions).skip(code, round_id, assignment_id, token)
