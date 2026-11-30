# Architecture and data model

## Locked stack (prototype)
Next.js App Router + TypeScript + Tailwind; optional shadcn components, Lucide, React Flow (@xyflow/react), Recharts, QR generation library. FastAPI + Pydantic v2 + SQLAlchemy 2 + psycopg + Alembic + PostgreSQL (pin compatible versions). Python 3.12 and Node 22 LTS are proposed base images; verify library compatibility, lock dependencies. pytest, Playwright, frontend typecheck/build. Groq SDK or direct HTTPS server adapter for Whisper and chat; device Web Speech synthesis; no paid mandatory services. Core libraries are open source; hosted inference and GitHub are services with separate terms/quotas. Docker Desktop licensing differs from Docker Engine; check eligibility. Use only tested and licensed dependencies. No Redis, WebSockets, vector DB, LangChain, or model training. Use polling rather than SSE to simplify tunnel/hosting, state synchronization and retries.

## Context and container diagram
```mermaid
flowchart LR
  T[Teacher laptop] -->|HTTPS same origin| W[Next.js frontend :3000]
  S[Student phones] -->|HTTPS same origin| W
  W -->|Internal HTTP /api/v1| B[FastAPI :8000]
  B -->|SQL transactions| D[(PostgreSQL :5432)]
  B -->|Audio in memory / HTTPS| G[Groq STT]
  B -->|Minimized transcript / HTTPS| L[Groq chat]
  W -->|On-device browser interface| V[SpeechSynthesis voices]
```
Only frontend host port 3000 published. Backend and DB on internal Compose network (not published by default). Next.js server catchall proxy `/api/v1/[...path]` forwards to fixed `BACKEND_INTERNAL_URL` (default http://backend:8000 inside Compose). Forward only expected headers (Authorization, Content-Type, Idempotency-Key, optional request ID); raw multipart body intact; preserve upstream status and JSON; no automatic redirects, cache, logging bodies or arbitrary URL selection. Use runtime server env, not NEXT_PUBLIC internal DNS. Cap body size; avoid parsing multipart in proxy; route not statically cached. Browser fetch same-origin relative URLs. Backend readiness waits for DB health + migrations; health endpoint includes DB connectivity, not AI readiness. One backend process, DB volume. Build from lockfiles, no mandatory secret, cloud account, model download or host-language install. Compose uses default interpolation not mandatory env_file. Optional HTTPS tunnel only for trusted tests; public hosting requires separate checks.

## Components
```mermaid
flowchart TD
  API[FastAPI typed routers] --> AUTH[Capability authorization]
  AUTH --> SESSION[Session / round service]
  AUTH --> VOICE[Voice and teacher intent service]
  AUTH --> CHAT[Conversation service]
  CHAT --> STT[Transcription adapter]
  CHAT --> DIAG[Diagnostic adapter + evidence validator]
  VOICE --> STT
  VOICE --> CMD[Allowlisted intent validator]
  SESSION --> SCHED[Deterministic scheduler]
  CHAT --> SCHED
  SCHED --> GRAPH[Immutable approved topic graph]
  DIAG --> GRAPH
  API --> AGG[Aggregation and intervention service]
  AGG --> GRAPH
  API --> RE[Matched reassessment]
  API --> SIM[Validated simulation config]
  SESSION --> DB[(Repositories / DB)]
  CHAT --> DB
  AGG --> DB
  RE --> DB
  SIM --> DB
```
Suggested repo: frontend/src/app + features/{session,voice,student,dashboard,simulation} + lib/api + components; backend/app/{api,core,models,schemas,services,providers,repositories}; backend/alembic; content/topic-packs; tests/e2e; scripts; docs; phases. Keep business rules backend-side except deterministic visualization calculations (shared test vectors). Do not use a separate database per feature. Commit migration scripts and generated API types/check script.

## Sequence: teacher
```mermaid
sequenceDiagram
  actor T as Teacher
  participant UI as Browser
  participant API as FastAPI
  participant P as Provider
  participant DB as Postgres
  T->>UI: Tap mic, speak, stop
  UI->>API: Multipart audio (bounded)
  API->>P: Transcribe without persistent file
  P-->>UI: via API: transcript and uncertainty
  T->>UI: Confirm/edit transcript
  UI->>API: Parse command (draft context)
  API->>P: Structured allowed intent
  API-->>UI: Validated preview, no mutation
  T->>UI: Confirm draft
  UI->>API: Create session idempotently
  API->>DB: Store graph snapshot, credentials hashes, round lobby
  API-->>UI: Session code, teacher capability (once)
  T->>UI: Start after joins
  UI->>API: Start authorized round
  API->>DB: Set deadline using server clock
```
Draft can be client-side until create; local text/voice controls work against same create endpoint. Teacher commands after creation must be parsed with scoped state and authorized before any action. A pending structured intent is displayed then applied by existing typed endpoints, never execute arbitrary model output. Start and confirm are distinct: confirm creates lobby; start sets deadline.

## Sequence: student and evidence
```mermaid
sequenceDiagram
  actor S as Student
  participant UI as Student browser
  participant API as FastAPI
  participant DB as Postgres
  participant AI as STT / diagnosis
  S->>UI: Join code, consent/language
  UI->>API: Join
  API->>DB: Create participant + token hash
  UI->>API: GET state, POST next
  API->>DB: Reserve assignment under lock
  API-->>UI: Question + deadline
  S->>UI: Record / stop
  UI->>API: STT multipart with participant credential
  API->>AI: Audio (no app storage)
  API-->>UI: Transcript, uncertainty flags
  S->>UI: Confirm or edit transcript
  UI->>API: Submit answer with stable attempt ID
  API->>DB: Reserve attempt; release transaction
  API->>AI: Rubric + confirmed dialogue
  API->>DB: Re-lock, validate time/state, commit evidence or follow-up
  API-->>UI: Follow-up or neutral completion
  Note over UI,DB: Poll teacher and student state; never reveal diagnosis to student mid-check
```
No database transaction or row lock held over external calls. Use request/attempt UUID idempotency and row-level locking in a consistent order (session, round, assignment, attempt); expired/stale attempt can be retried with same ID after lease expiration if not finalized; only one lease owner may commit (lease nonce). Late result does not mutate completed evidence. If an attempt fails, retry same key or explicitly abandon before a new submission. Student network refresh gets assignment status, committed reply and remaining time. Do not persist raw audio; temporary memory/spooled upload closed immediately in finally; no audio logs or saved sample recordings. Provider processing/retention external, disclose.

## State machines
```mermaid
stateDiagram-v2
  [*] --> LOBBY: confirmed draft
  LOBBY --> ACTIVE: teacher start
  ACTIVE --> COMPLETE: deadline or authorized end
  COMPLETE --> LOBBY: create reassessment round
  COMPLETE --> DELETED: deletion or retention expiry
```
Each round separately lobby/active/complete, one current round per session. Session remains available for reassessment, with no mutation of prior round results. Effective phase computed server-side even if no background worker has run; finalization idempotent on read/write and periodic sweeper. Early end sets effective deadline min(old,now). In-flight/abandoned incomplete assignments become insufficient evidence, untouched learners remain untested. At 0 seconds frontend stops recording/cancels and shows done; server still authoritative.
```mermaid
stateDiagram-v2
  [*] --> ASSIGNED
  ASSIGNED --> PROCESSING: confirmed answer
  PROCESSING --> FOLLOWUP: need evidence and time
  FOLLOWUP --> PROCESSING: next confirmed answer
  PROCESSING --> TERMINAL: valid outcome
  ASSIGNED --> TERMINAL: skip/expiry
  FOLLOWUP --> TERMINAL: skip/expiry
  PROCESSING --> TERMINAL: expiry
  PROCESSING --> ASSIGNED: retryable error (restore prior turn)
```
Client recorder states separate: idle/requesting_permission/recording/uploading/transcript_review/error; stop media tracks on cancel/unmount/deadline; no automatic microphone activation. Max 2 diagnostic followups; transcription retries do not consume that count. Never reveal correct answer during initial diagnostic.

## ER diagram
```mermaid
erDiagram
  SESSION ||--o{ ROUND : contains
  SESSION ||--o{ PARTICIPANT : enrolls
  ROUND ||--o{ ASSIGNMENT : has
  PARTICIPANT ||--o{ ASSIGNMENT : receives
  ASSIGNMENT ||--o{ ATTEMPT : contains
  ASSIGNMENT ||--o| DIAGNOSIS : concludes
  ROUND ||--o{ ROUND_MEMBER : includes
  PARTICIPANT ||--o{ ROUND_MEMBER : participates
  ROUND ||--o{ SCHEDULER_EVENT : records
```
Use UUIDs, UTC timestamptz, explicit enum/checks, indexed FKs, cascading deletion. Topic pack immutable JSON snapshot on session, concept/question IDs strings scoped to snapshot, validated references in app; avoid mutable curriculum tables. Suggested columns (adapt only with documented compatibility):
- sessions: id, unique uppercase random 8-char code, teacher_token_hash (SHA256 of high-entropy random token), pack_snapshot JSONB, objective_ids JSONB, created_at, updated_at, current_round_id nullable, deleted/expiry handling. Teacher capability random >=256 bits. No name. Code not authorization.
- rounds: id, session_id, number unique per session, kind INITIAL/REASSESS, parent_round_id nullable, focus_concept_ids, duration_seconds, status, created_at, started_at, deadline_at, completed_at; optional expected_size nullable teacher input. One non-complete round per session enforced transactionally. Reassess parent initial completed round, immutable focus concepts, use different questions.
- participants: id, session_id, token_hash, language, created_at, last_seen_at; unique token hash; opaque pseudonym not exposed to teacher. Local storage per code; token only returned on join or idempotent client-token registration (see API). No global student IDs.
- round_members: round_id, participant_id, joined_at; composite primary key, scope by session. Count baseline cohort snapshots at start plus late joiners accepted while active; report joined vs expected separately. Reassessment membership begins when participant visits/opts in; new participants can join but not included in matched pairs.
- assignments: id, round_id, participant_id, concept_id, question_id, current_question_text, status, followup_count 0..2, asked_at, finished_at, allocation_reason, previous/next fields as needed; unique (round, participant, concept), at most one open assignment per round/participant (partial unique index). Question selection server-side. At most 2 concepts per participant per round configurable; no repeat concept in same round.
- attempts: id client UUID, assignment_id, turn_index, transcript (confirmed, sanitized), input_mode, transcript_status, state PROCESSING/COMMITTED/RETRYABLE/ABANDONED, lease_nonce, lease_expires_at, response_json (student-safe), created_at; unique id; unique committed (assignment, turn_index), reject payload mismatch on retry; avoid storing PII if volunteered; cap text length; no raw audio.
- diagnoses: assignment_id unique FK, outcome UNDERSTOOD/MISCONCEPTION/INSUFFICIENT, misconception_id nullable, evidence_refs JSONB (turn ids + exact spans), strength, method (LLM/RULE/UNAVAILABLE), rubric_version, created_at. No separate count table initially; derive stats from these rows.
- scheduler_events: id, round_id, assignment_id, reason_code, aggregate reason text safe to expose, score components JSONB, created_at. Teacher dashboard sees aggregate decisions only, not identities.
- optional idempotency/create requests: hashed client operation ID + payload hash, cached safe response or deterministic token registration. Avoid storing raw bearer credentials. Use random client-generated high-entropy teacher/student tokens sent only on initial create/join over HTTPS; server stores hash and idempotently resolves same token and payload. Validate token format and entropy length; generate using crypto.randomUUID pairs or crypto.getRandomValues 32 bytes. Do not accept supplied participant ID for authorization.

## Synchronization and security
Poll GET state every ~2s while active with backoff, no overlap; teacher dashboard GET aggregates. Server returns now/deadline/version, ignore older responses, refetch after mutation/focus. On network reconnect restore tokens; do not rejoin duplicate. Capability token `Authorization: Bearer ...`, scoped to session and role. Never log credentials; no tokens in URLs. Rate-limit creates, joins, transcription and LLM calls per participant/session and global instance; provider concurrency semaphore and rolling request/token budgets; one process initially; limits reset on restart so public deployment needs stronger durable quota control. Default `PUBLIC_AI_ENABLED=false` for public deployment unless explicit protected configuration; local trusted full mode enabled with key and config. For public demo protect AI using a server-configured invite code (entered by tester) or disable paid AI and clearly label text fallback; no required login for default main page. Teacher deletion authorized; purge old data. No uncontrolled public tunnel with a live paid key. Use HTTPS for non-local mic. XSS: escape transcript text; no dangerous HTML; bound size/duration, actual file format validation, no subprocess shell injection. Do not claim production security.

## Phase 11 implementation

The browser confirms the transcript and submits one stable UUID with `Prefer: respond-async`. The PostgreSQL transaction accepts it before the server deadline and returns 202. The student can poll the receipt or restore an open question after a refresh. The single backend process runs bounded consumers. They claim attempts by lease, release the transaction before provider I/O, and fence final writes by the lease nonce. Existing v1 round status remains compatible; a dashboard flag derives finalization from live queued attempts after cutoff. Work gets up to 45 seconds after cutoff, after which unresolved submissions fail operationally. User-facing completion is persisted with the final allocation decision. The existing room retention and deliberate deletion cascade through attempts and reflections.

Generated drafts are private rows with a hashed capability, content hash, two-hour expiration and single approval. Creating a room validates and locks that revision before copying the approved pack into the existing immutable snapshot. The snapshot drives question allocation, vocabulary, diagnosis, recommendations and reassessment. The optional Gemini HTTP adapter receives consented teaching notes for generation only, with its own budget. No student audio or responses use that route.

Speech quality checks inspect decoded PCM once, with no app-controlled audio persistence. Playback and the standalone microphone test stay local in the browser. Browser storage exceptions fall back to an in-memory capability for the open tab, with an explicit recovery limitation.

## Phase 11B evidence and finalization

Validated observations live on the existing attempt. The assignment’s terminal diagnosis reconciles them and no longer depends on the final attempt alone. A checked reflection keeps its own lease and evidence references. Classroom aggregation gives each member at most one finding per concept, preferring question evidence when both sources are available. Pending work has a cutoff separate from the last accepted answer.

Finalization acquires the existing classroom lock, creates the report and member recaps, and persists both results atomically. Periodic finalization and authorized reads use the same path. Automatic optional synthesis runs under a separate recoverable lease, receives approved curriculum and aggregated counts, and can choose only an observed priority and an approved action. PostgreSQL findings and counts remain authoritative.

The exact configured origin can use HTTP only on loopback. Public deployments require HTTPS. API keys remain server-only, and the same classroom role and provider budgets apply to no-code voice.
