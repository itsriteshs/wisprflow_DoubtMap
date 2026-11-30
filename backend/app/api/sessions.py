from collections import deque
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.domain.errors import DomainError
from app.schemas.sessions import CreateSession, JoinSession, JoinedSession, ReassessmentRequest, RoundState, SessionCode, SessionInput, SimulationConfig, SimulationPatch, StudentSession, TeacherSession
from app.services.sessions import SessionService, invalid_capability


router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])
bearer = HTTPBearer(auto_error=False)
OptionalBearer = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


class AdmissionLimits:
    def __init__(self) -> None:
        self.requests: dict[str, deque[float]] = {"create": deque(), "join": deque(), "intent": deque(), "generation": deque()}
        self.lock = Lock()

    def check(self, action: str, limit: int) -> None:
        with self.lock:
            now = monotonic()
            recent = self.requests[action]
            while recent and recent[0] <= now - 60:
                recent.popleft()
            if len(recent) >= limit:
                raise DomainError(429, "RATE_LIMITED", "Too many session requests. Try again shortly.", {
                    "Retry-After": str(max(1, int(61 - (now - recent[0])))),
                })
            recent.append(now)


def session_service(request: Request) -> SessionService:
    return request.app.state.session_service


def capability(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> str:
    if credentials is None:
        raise invalid_capability()
    return credentials.credentials


Service = Annotated[SessionService, Depends(session_service)]
Token = Annotated[str, Depends(capability)]


@router.post("")
def create_session(request: Request, body: CreateSession, service: Service) -> TeacherSession:
    request.app.state.admission_limits.check("create", 60)
    return service.create(body)


@router.post("/{code}/join")
def join_session(code: SessionCode, request: Request, body: JoinSession, service: Service) -> JoinedSession:
    request.app.state.admission_limits.check("join", 300)
    return service.join(code, body)


@router.get("/{code}/teacher/state")
def teacher_state(code: SessionCode, token: Token, service: Service) -> TeacherSession:
    return service.teacher_state(code, token)


@router.get("/{code}/student/state")
def student_state(code: SessionCode, token: Token, service: Service) -> StudentSession:
    return service.student_state(code, token)


@router.post("/{code}/rounds/{round_id}/start")
def start_round(code: SessionCode, round_id: UUID, body: SessionInput, token: Token, service: Service) -> RoundState:
    return service.change_round(code, round_id, token, "start")


@router.post("/{code}/rounds/{round_id}/end")
def end_round(code: SessionCode, round_id: UUID, body: SessionInput, token: Token, service: Service) -> RoundState:
    return service.change_round(code, round_id, token, "end")


@router.delete("/{code}", status_code=204)
def delete_session(code: SessionCode, token: Token, service: Service) -> Response:
    service.delete(code, token)
    return Response(status_code=204)

@router.patch("/{code}/simulation")
def update_simulation(code: SessionCode, body: SimulationPatch, token: Token, service: Service) -> SimulationConfig:
    return service.update_simulation(code, token, body)


@router.post("/{code}/rounds/{round_id}/reassess")
def reassess(code: SessionCode, round_id: UUID, body: ReassessmentRequest, token: Token, service: Service) -> RoundState:
    return service.reassess(code, round_id, token, body)
