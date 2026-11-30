from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from secrets import choice
from uuid import UUID, uuid4
import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import engine
from app.domain.errors import DomainError
from app.models.diagnostic import Assignment
from app.models.generated import Draft
from app.models.sessions import ClassroomSession, Participant, RetiredSessionCode, Round, RoundMember
from app.repositories import diagnostic
from app.repositories import sessions as repository
from app.schemas.sessions import CreateSession, JoinSession, JoinedSession, ReassessmentRequest, RoundState, SimulationConfig, SimulationPatch, StudentRoundState, StudentSession, TeacherSession
from app.schemas.topics import TopicPack
from app.schemas.generated import GeneratedLesson
from app.services.generated import build_pack, check_revision, owned_draft
from app.services.topics import approved_graph


CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CAPABILITY = re.compile(r"[ts]_[0-9a-f]{64}")


def new_code() -> str:
    return "".join(choice(CODE_ALPHABET) for _ in range(8))


def utc_now() -> datetime:
    return datetime.now(UTC)


def token_hash(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


def expired_session() -> DomainError:
    return DomainError(410, "SESSION_GONE", "This classroom session has expired or was deleted.")


def invalid_capability() -> DomainError:
    return DomainError(
        401, "INVALID_CAPABILITY", "This browser does not have access to that session.",
        {"WWW-Authenticate": "Bearer"},
    )


def wrong_scope() -> DomainError:
    return DomainError(403, "CAPABILITY_SCOPE", "This credential cannot be used for that role or session.")


class SessionService:
    def __init__(
        self, packs: Mapping[str, TopicPack], *, clock: Callable[[], datetime] = utc_now,
        code_factory: Callable[[], str] = new_code,
    ) -> None:
        self.packs = packs
        self.clock = clock
        self.code_factory = code_factory
        self.retention = timedelta(hours=settings.data_retention_hours)

    def create(self, body: CreateSession) -> TeacherSession:
        digest = token_hash(body.teacher_token.get_secret_value())
        with Session(engine) as db, db.begin():
            existing = repository.session_by_teacher(db, digest)
            if existing:
                return self._replay_creation(db, existing, body)
            proposal = None
            if body.topic_id.startswith("generated_") and body.draft_revision:
                proposal = owned_draft(db, body.topic_id, digest, self.clock())
                # The row lock serializes approval with edits and other creation attempts.
                existing = repository.session_by_teacher(db, digest)
                if existing:
                    return self._replay_creation(db, existing, body)
                check_revision(proposal, body.draft_revision)
                pack = build_pack(proposal.id, GeneratedLesson.model_validate(proposal.content))
            else:
                pack = self.packs.get(body.topic_id)
            if pack is None:
                raise DomainError(404, "TOPIC_NOT_FOUND", "This topic is unavailable.")
            try:
                graph = approved_graph(pack, body.objective_ids)
            except ValueError as error:
                raise DomainError(400, "INVALID_OBJECTIVES", "Select objectives from the chosen topic.") from error

            for _ in range(12):
                now = self.clock()
                classroom = repository.insert_session(db, {
                    "id": uuid4(), "code": self.code_factory(), "teacher_token_hash": digest,
                    "pack_snapshot": pack.model_dump(mode="json", by_alias=True),
                    "objective_ids": list(graph.objective_ids), "created_at": now,
                    "updated_at": now, "expires_at": now + self.retention,
                    "draft_revision": body.draft_revision, "assessment_mode": body.mode, "final_reflection": body.final_reflection,
                })
                if classroom is None:
                    existing = repository.session_by_teacher(db, digest)
                    if existing:
                        return self._replay_creation(db, existing, body)
                    continue
                # Check after insert. If a classroom with this code was just removed,
                # its deletion and tombstone commit before the insert can succeed.
                retired = db.get(RetiredSessionCode, classroom.code)
                if retired is not None and retired.expires_at > now:
                    db.delete(classroom)
                    db.flush()
                    continue

                current = Round(
                    id=uuid4(), session_id=classroom.id, number=1, kind="INITIAL",
                    created_at=now, status="LOBBY", version=1,
                    focus_concept_ids=[concept.id for concept in graph.concepts],
                    duration_seconds=body.duration_seconds, expected_size=body.expected_size,
                )
                db.add(current)
                classroom.current_round_id = current.id
                if proposal:
                    proposal.approved_at = now
                return TeacherSession(
                    code=classroom.code, round_state=self._teacher_round(db, current, now),
                    approved_graph=graph, simulation=self._simulation(classroom),
                )
        raise DomainError(503, "CODE_UNAVAILABLE", "Could not generate a session code. Try again.")

    def _replay_creation(self, db: Session, classroom: ClassroomSession, body: CreateSession) -> TeacherSession:
        now = self.clock()
        self._ensure_retained(classroom, now)
        current = db.get(Round, classroom.current_round_id)
        initial = current if current.kind == "INITIAL" else db.get(Round, current.parent_round_id)
        if (
            classroom.pack_snapshot["id"] != body.topic_id
            or set(classroom.objective_ids) != set(body.objective_ids)
            or initial.duration_seconds != body.duration_seconds
            or initial.expected_size != body.expected_size
            or classroom.draft_revision != body.draft_revision
            or classroom.assessment_mode != body.mode
            or classroom.final_reflection != body.final_reflection
        ):
            raise DomainError(409, "CREATE_CONFLICT", "This creation credential is tied to a different draft.")
        self._resolve_deadline(db, classroom, current, now)
        return self._teacher_view(db, classroom, current, now)

    @contextmanager
    def _session(self, code: str) -> Iterator[tuple[Session, ClassroomSession, datetime]]:
        with Session(engine) as db, db.begin():
            classroom = repository.session_by_code(db, code)
            now = self.clock()
            if classroom is None:
                retired = db.get(RetiredSessionCode, code)
                if retired and retired.expires_at > now:
                    raise expired_session()
                raise DomainError(404, "SESSION_NOT_FOUND", "No classroom session has that code.")
            self._ensure_retained(classroom, now)
            yield db, classroom, now

    @staticmethod
    def _ensure_retained(classroom: ClassroomSession, now: datetime) -> None:
        if classroom.expires_at <= now:
            raise expired_session()

    def join(self, code: str, body: JoinSession) -> JoinedSession:
        digest = token_hash(body.participant_token.get_secret_value())
        with self._session(code) as (db, classroom, now):
            participant = repository.participant_by_token(db, digest)
            if participant is not None and participant.session_id != classroom.id:
                raise wrong_scope()

            current = db.get(Round, classroom.current_round_id)
            self._resolve_deadline(db, classroom, current, now)
            if participant is None:
                if current.status == "COMPLETE":
                    raise DomainError(409, "ROUND_COMPLETE", "This assessment has already ended.")
                participant = repository.insert_participant(db, {
                    "id": uuid4(), "session_id": classroom.id, "token_hash": digest,
                    "language": body.language, "created_at": now, "last_seen_at": now,
                })
                if participant is None:
                    # The same credential raced to join a different session.
                    raise wrong_scope()
                db.add(RoundMember(
                    round_id=current.id, participant_id=participant.id,
                    session_id=classroom.id, joined_at=now,
                ))
                self._touch(classroom, current, now)
            else:
                self._note_seen(participant, now)

            return JoinedSession(participant_id=participant.id, round_state=self._student_round(current, now))

    @staticmethod
    def _simulation(classroom: ClassroomSession) -> SimulationConfig | None:
        if classroom.pack_snapshot["id"] != "tcp_congestion_control":
            return None
        return SimulationConfig(threshold=classroom.simulation_threshold,
                                show_misconception=classroom.simulation_show_misconception)

    def update_simulation(self, code: str, token: str, body: SimulationPatch) -> SimulationConfig:
        with self.teacher_round_scope(code, None, token, resolve_deadline=False) as (_, room, _, _now):
            if self._simulation(room) is None:
                raise DomainError(400, "SIMULATION_UNAVAILABLE", "Use the approved teaching plan for this topic.")
            if body.threshold is not None:
                room.simulation_threshold = body.threshold
            if body.show_misconception is not None:
                room.simulation_show_misconception = body.show_misconception
            return self._simulation(room)

    def reassess(self, code: str, round_id: UUID, token: str, body: ReassessmentRequest) -> RoundState:
        with self.teacher_round_scope(code, round_id, token, historical=True) as (db, room, source, now):
            if source.kind != "INITIAL" or source.status != "COMPLETE":
                raise DomainError(409, "REASSESS_SOURCE", "Complete the initial assessment first.")
            if diagnostic.finalizing(db, source.id):
                raise DomainError(409, "ROUND_FINALIZING", "Wait for accepted responses to finish checking before reassessing.")
            existing = db.scalar(select(Round).where(
                Round.session_id == room.id, Round.number == source.number + 1,
            ))
            requested = sorted(body.concept_ids)
            if existing:
                if (existing.operation_id == body.operation_id and existing.focus_concept_ids == requested
                        and existing.duration_seconds == body.duration_seconds):
                    self._resolve_deadline(db, room, existing, now)
                    return self._teacher_round(db, existing, now)
                raise DomainError(409, "REASSESS_CONFLICT", "A reassessment already exists for this classroom.")
            pack = TopicPack.model_validate(room.pack_snapshot)
            variants = {q.concept_id for q in pack.questions if q.kind == "REASSESS"}
            if not set(requested) <= (set(source.focus_concept_ids) & variants):
                raise DomainError(400, "INVALID_FOCUS", "Choose assessed concepts with approved alternate questions.")
            if room.current_round_id != source.id:
                raise DomainError(409, "REASSESS_CONFLICT", "This classroom already has a newer round.")
            current = Round(id=uuid4(), session_id=room.id, parent_round_id=source.id, operation_id=body.operation_id,
                            number=source.number + 1, kind="REASSESS", focus_concept_ids=requested,
                            duration_seconds=body.duration_seconds, status="LOBBY", version=1, created_at=now)
            db.add(current)
            room.current_round_id = current.id
            room.updated_at = now
            room.expires_at = now + self.retention
            return self._teacher_round(db, current, now)

    def teacher_state(self, code: str, token: str) -> TeacherSession:
        with self._session(code) as (db, classroom, now):
            self._authorize(db, classroom, token, "teacher")
            current = db.get(Round, classroom.current_round_id)
            self._resolve_deadline(db, classroom, current, now)
            return self._teacher_view(db, classroom, current, now)

    @contextmanager
    def teacher_round_scope(self, code: str, round_id: UUID | None, token: str, *, resolve_deadline=True, historical=False):
        with self._session(code) as (db, classroom, now):
            self._authorize(db, classroom, token, "teacher")
            if not historical and round_id is not None and classroom.current_round_id != round_id:
                raise DomainError(404, "ROUND_NOT_FOUND", "This is not the current round for this session.")
            current = db.get(Round, round_id or classroom.current_round_id)
            if current is None or current.session_id != classroom.id:
                raise DomainError(404, "ROUND_NOT_FOUND", "This round is unavailable for this session.")
            if resolve_deadline:
                self._resolve_deadline(db, classroom, current, now)
            yield db, classroom, current, now

    def teacher_intent_context(self, code: str, token: str):
        with self.teacher_round_scope(code, None, token, resolve_deadline=False) as (_, classroom, current, now):
            status = "COMPLETE" if current.deadline_at and current.deadline_at <= now else current.status
            return status, set(current.focus_concept_ids), TopicPack.model_validate(classroom.pack_snapshot), current.kind

    def student_state(self, code: str, token: str) -> StudentSession:
        with self._session(code) as (db, classroom, now):
            participant = self._authorize(db, classroom, token, "student")
            current = db.get(Round, classroom.current_round_id)
            self._resolve_deadline(db, classroom, current, now)
            self._note_seen(participant, now)
            return StudentSession(
                participant_id=participant.id, language=participant.language,
                topic_title=classroom.pack_snapshot["title"],
                is_round_member=db.get(RoundMember, (current.id, participant.id)) is not None,
                previous_round_id=(current.parent_round_id if current.parent_round_id
                                   and db.get(RoundMember, (current.parent_round_id, participant.id)) else None),
                round_state=self._student_round(current, now),
            )

    @contextmanager
    def student_round_scope(self, code: str, round_id: UUID, token: str, *, opt_in=False, historical=False):
        with self._session(code) as (db, classroom, now):
            participant = self._authorize(db, classroom, token, "student")
            if not historical and classroom.current_round_id != round_id:
                raise DomainError(404, "ROUND_NOT_FOUND", "This is not the current round.")
            current = db.get(Round, round_id, with_for_update=True)
            if current is None or current.session_id != classroom.id:
                raise DomainError(404, "ROUND_NOT_FOUND", "This round is unavailable for this session.")
            self._resolve_deadline(db, classroom, current, now)
            if db.get(RoundMember, (round_id, participant.id)) is None:
                if not opt_in or current.kind != "REASSESS":
                    raise wrong_scope()
                if current.status != "COMPLETE":
                    db.add(RoundMember(round_id=round_id, participant_id=participant.id,
                                       session_id=classroom.id, joined_at=now))
                    self._touch(classroom, current, now)
            yield db, classroom, current, participant, now

    @contextmanager
    def response_job_scope(self, code: str, round_id: UUID, participant_id: UUID):
        with self._session(code) as (db, classroom, now):
            current = db.get(Round, round_id, with_for_update=True)
            participant = db.get(Participant, participant_id)
            if (current is None or current.session_id != classroom.id or participant is None
                    or participant.session_id != classroom.id or db.get(RoundMember, (round_id, participant_id)) is None):
                raise DomainError(404, "ROUND_NOT_FOUND", "This round is unavailable for this session.")
            self._resolve_deadline(db, classroom, current, now)
            yield db, classroom, current, participant, now

    def assignment_voice_context(self, code: str, round_id: UUID, assignment_id: UUID, token: str):
        with self.student_round_scope(code, round_id, token) as (db, classroom, current, participant, _):
            item = db.get(Assignment, assignment_id)
            if item is None or item.round_id != round_id or item.participant_id != participant.id:
                raise DomainError(404, "ASSIGNMENT_NOT_FOUND", "This question is unavailable in your assessment.")
            if current.status == "COMPLETE":
                raise DomainError(410, "ROUND_EXPIRED", "The assessment has ended.")
            if current.status != "ACTIVE" or item.status not in {"ASSIGNED", "FOLLOWUP"}:
                raise DomainError(409, "TURN_CLOSED", "This question cannot accept recordings.")
            return tuple(classroom.pack_snapshot.get("speech_terms", ())), current.deadline_at

    def voice_context(
        self, code: str, round_id: UUID | None, token: str, role: str,
    ) -> tuple[tuple[str, ...], datetime | None]:
        conflict = None
        with self._session(code) as (db, classroom, now):
            self._authorize(db, classroom, token, role)
            if round_id is not None and classroom.current_round_id != round_id:
                raise DomainError(404, "ROUND_NOT_FOUND", "This is not the current round for this session.")
            current = db.get(Round, classroom.current_round_id)
            self._resolve_deadline(db, classroom, current, now)
            if role == "student":
                if current.status == "COMPLETE":
                    conflict = DomainError(410, "ROUND_EXPIRED", "The assessment has ended.")
                elif current.status != "ACTIVE":
                    conflict = DomainError(409, "ROUND_NOT_ACTIVE", "Wait for your teacher to start the assessment.")
            terms = tuple(classroom.pack_snapshot.get("speech_terms", ()))
            deadline = current.deadline_at if role == "student" else None
        if conflict:
            raise conflict
        return terms, deadline

    def change_round(self, code: str, round_id: UUID, token: str, action: str) -> RoundState:
        conflict = None
        with self._session(code) as (db, classroom, now):
            self._authorize(db, classroom, token, "teacher")
            if classroom.current_round_id != round_id:
                raise DomainError(404, "ROUND_NOT_FOUND", "This is not the current round for this session.")
            current = db.get(Round, round_id)
            self._resolve_deadline(db, classroom, current, now)
            if action == "start":
                if current.status == "COMPLETE":
                    conflict = DomainError(409, "ROUND_COMPLETE", "A completed assessment cannot be restarted.")
                elif current.status == "LOBBY":
                    current.status = "ACTIVE"
                    current.started_at = now
                    current.deadline_at = now + timedelta(seconds=current.duration_seconds)
                    classroom.expires_at = current.deadline_at + self.retention
                    self._touch(classroom, current, now)
            elif current.status == "LOBBY":
                conflict = DomainError(409, "ROUND_NOT_STARTED", "Start the assessment before ending it.")
            elif current.status == "ACTIVE":
                self._complete(db, classroom, current, now)

            result = self._teacher_round(db, current, now)
        if conflict:
            raise conflict
        return result

    def delete(self, code: str, token: str) -> None:
        with self._session(code) as (db, classroom, now):
            self._authorize(db, classroom, token, "teacher")
            self._retire(db, classroom, now)

    def sweep(self) -> None:
        now = self.clock()
        with Session(engine) as db, db.begin():
            repository.discard_old_codes(db, now)
            db.execute(delete(Draft).where(Draft.expires_at <= now))
            for classroom in repository.due_sessions(db, now, limit=100):
                current = db.get(Round, classroom.current_round_id)
                self._resolve_deadline(db, classroom, current, now)
                if classroom.expires_at <= now:
                    self._retire(db, classroom, now)

    def _retire(self, db: Session, classroom: ClassroomSession, now: datetime) -> None:
        retired = db.get(RetiredSessionCode, classroom.code)
        if retired is None:
            db.add(RetiredSessionCode(code=classroom.code, expires_at=now + self.retention))
        else:
            retired.expires_at = now + self.retention
        db.delete(classroom)

    @staticmethod
    def _authorize(db: Session, classroom: ClassroomSession, token: str, role: str) -> Participant | None:
        if not CAPABILITY.fullmatch(token):
            raise invalid_capability()
        digest = token_hash(token)
        if token.startswith("t_"):
            if compare_digest(digest, classroom.teacher_token_hash):
                if role == "teacher":
                    return None
                raise wrong_scope()
            # An unlocked lookup avoids locking a second classroom in this transaction.
            known = db.scalar(select(ClassroomSession.id).where(ClassroomSession.teacher_token_hash == digest))
            if known is not None:
                raise wrong_scope()
        else:
            participant = repository.participant_by_token(db, digest)
            if participant is not None:
                if role == "student" and participant.session_id == classroom.id:
                    return participant
                raise wrong_scope()
        raise invalid_capability()

    @staticmethod
    def _note_seen(participant: Participant, now: datetime) -> None:
        if now - participant.last_seen_at >= timedelta(seconds=30):
            participant.last_seen_at = now

    @staticmethod
    def _touch(classroom: ClassroomSession, current: Round, now: datetime) -> None:
        current.version += 1
        classroom.updated_at = now

    def _complete(self, db: Session, classroom: ClassroomSession, current: Round, effective_end: datetime) -> None:
        diagnostic.expire_assignments(db, current.id, effective_end, classroom.pack_snapshot["version"])
        current.status = "COMPLETE"
        current.deadline_at = effective_end
        current.completed_at = effective_end
        classroom.expires_at = effective_end + self.retention
        self._touch(classroom, current, effective_end)

    def _resolve_deadline(self, db: Session, classroom: ClassroomSession, current: Round, now: datetime) -> None:
        if current.status == "ACTIVE" and current.deadline_at <= now:
            self._complete(db, classroom, current, current.deadline_at)

    @staticmethod
    def _student_round(current: Round, now: datetime) -> StudentRoundState:
        return StudentRoundState(
            round_id=current.id, number=current.number, kind=current.kind, status=current.status,
            started_at=current.started_at, deadline_at=current.deadline_at, completed_at=current.completed_at,
            duration_seconds=current.duration_seconds, server_now=now,
            focus_concept_ids=current.focus_concept_ids, version=current.version,
        )

    def _teacher_round(self, db: Session, current: Round, now: datetime) -> RoundState:
        return RoundState(
            **self._student_round(current, now).model_dump(),
            joined_count=repository.joined_count(db, current.id), completed_count=diagnostic.completed_count(db, current.id),
            expected_size=current.expected_size,
        )

    def _teacher_view(self, db: Session, classroom: ClassroomSession, current: Round, now: datetime) -> TeacherSession:
        # Only a public projection of the immutable database snapshot leaves the service.
        pack = TopicPack.model_validate(classroom.pack_snapshot)
        return TeacherSession(
            code=classroom.code, round_state=self._teacher_round(db, current, now),
            approved_graph=approved_graph(pack, classroom.objective_ids),
            simulation=self._simulation(classroom), parent_round_id=current.parent_round_id,
        )
