# API contract (v1)

All browser requests relative `/api/v1`; FastAPI generates OpenAPI and frontend types are checked/generated. JSON snake_case; dates ISO UTC; UUIDs; enums uppercase. Errors `{ "error": {"code":"ROUND_EXPIRED","message":"...","retryable":false}, "request_id":"..." }`. Wrap FastAPI validation errors consistently, no stack traces. 400 invalid intent/input; 401 invalid capability; 403 role/session mismatch; 404 unknown code; 409 conflict/state/idempotency; 410 expired/deleted; 413 oversized; 422 schema; 429 limits with Retry-After when available; 503 provider unavailable/key not set; 504 provider timeout. No raw provider messages or keys.

## Shared types
- `TopicSummary {id,title,description,version,concepts:[{id,label}]}`; `TopicPack` includes approved edges, rubrics and intervention references. Student must not receive rubrics or answer keys.
- `RoundState {round_id, number,kind,status,started_at,deadline_at,duration_seconds,server_now,focus_concept_ids,joined_count,completed_count,expected_size?,version}`. No teacher-only aggregates on student responses.
- `AssignmentView {assignment_id,concept_id,question_text,question_id,followup_count,turn_index,status,deadline_at,server_now,language}`; no diagnoses/answer keys in student API. Assignment views also include optional `question_language` for the question text and read-aloud. The existing `language` field remains the student’s response preference. Follow-up question id may be derived server ID; base question ID immutable.
- `InputMode`: VOICE or TEXT; `TranscriptStatus`: CONFIRMED, EDITED, UNCERTAIN (uncertain must clarify or insufficient, not scored).
- `ProviderStatus {stt:AVAILABLE|KEY_NOT_SET|DISABLED|UNAVAILABLE,reasoner:...,tts:CLIENT_DEPENDENT,mode:FULL|KEYLESS|DEGRADED}`. AVAILABLE = configured, not guarantee provider reachability; expose actual failures separately.

## Endpoints
| Method & path | Authorization | Input → output |
|---|---|---|
| GET /health | none | `{status,db}` readiness (503 if DB unavailable) |
| GET /capabilities | none | provider status, limits, no secret values |
| GET /topics | none | safe topic summaries |
| POST /teacher/intent | none for draft only, teacher token for session actions | `{transcript,code?,draft?,language?}` → structured pending intent + summary; no state mutation; rate limited; only approved context |
| POST /sessions | none | `{teacher_token,topic_id,objective_ids,duration_seconds,expected_size?}` → `{code,round_state,approved_graph}`; same token+same payload returns original session, mismatched payload 409 |
| POST /sessions/{code}/join | none | `{participant_token,language,consent:true}` → `{participant_id,round_state}`; same token restores same participant; allow late join during active if time permits; if complete, existing participant can see waiting; new joins only lobby/active |
| GET /sessions/{code}/teacher/state | teacher | state, approved graph, session-level simulation config and optional parent round ID |
| GET /sessions/{code}/student/state | student | state, language, topic title and current round membership; the browser restores its assignment through POST next |
| POST /sessions/{code}/rounds/{round_id}/start | teacher | `{}` → round_state; idempotently returns active, cannot restart complete |
| POST /sessions/{code}/rounds/{round_id}/end | teacher | `{}` → finalized round_state, idempotent |
| POST /voice/transcribe | teacher/student bearer when scoped; anonymous draft only with strict limits | multipart `{audio,language?,code?,round_id?,assignment_id?,purpose}` → `{transcript,detected_language?,uncertainty_flags:[],requires_confirmation:true}`; validate ownership and deadline for student |
| POST /sessions/{code}/rounds/{round_id}/next | student | `{}` → `{assignment:AssignmentView|null,state,reason?}`; explicit reassessment opt-in for a returning student; returns LOBBY with no assignment before start; otherwise restores or reserves an assignment when active and time allows |
| POST /sessions/{code}/rounds/{round_id}/assignments/{id}/answer | student owner | `{attempt_id,turn_index,transcript,input_mode,transcript_status}` → `{state:FOLLOWUP|COMPLETE|PROCESSING,assignment?,message}`; 202 processing if duplicate in flight; use same attempt ID for retry; no diagnosis |
| POST /sessions/{code}/rounds/{round_id}/assignments/{id}/skip | student owner | `{}` → neutral completion and INSUFFICIENT; no repeated counting |
| GET /sessions/{code}/rounds/{round_id}/dashboard | teacher | `{state,concepts,clusters,recommendations,allocation_summary}` from DB |
| POST /sessions/{code}/rounds/{round_id}/intervention | teacher | `{minutes:1..15}` → ranked approved explanations and time plan, no mutations |
| PATCH /sessions/{code}/simulation | teacher | `{threshold?:4|8|16|32,show_misconception?:boolean}` → persisted/validated sim configuration (only compatible TCP pack); idempotent set values |
| POST /sessions/{code}/rounds/{round_id}/reassess | teacher | `{operation_id,concept_ids,duration_seconds}` → new lobby, previous round intact; idempotency by session+operation ID; requires completed INITIAL; one reassessment for prototype |
| GET /sessions/{code}/rounds/{round_id}/comparison | teacher | reassessment round ID → matched counts, before/after, transitions and coverage |
| DELETE /sessions/{code} | teacher | delete session and dependent records; 204 |

Teacher draft preview graph may be returned from intent/create or separate safe GET `/topics/{id}/preview` with no rubric answer keys. All mutations verify code, role, round/assignment ownership, current state and effective deadline; old round cannot accept new evidence. Do not add frontend-only hidden routes as auth.

## Intent object
`{action:CREATE_DRAFT|MODIFY_DRAFT|CONFIRM_DRAFT|START_ROUND|REQUEST_INTERVENTION|OPEN_SIMULATION|UPDATE_SIMULATION|START_REASSESSMENT|CLARIFY|UNSUPPORTED, topic_id:null|string, concept_ids:[], duration_seconds:null|int, minutes:null|int, threshold:null|int, show_misconception:null|bool, message:string}`. Validate allowable fields per action, topic/concepts from pack, state and range. No automatic state-changing action just because transcript contains instruction; preview then user confirmation, voice confirmation for core demo. `START_REASSESSMENT` creates lobby; start separate. Ambiguous topics ask clarification. Do not send tokens to model. Keyless intent deterministic for common phrases; UI controls for everything. Instructor can choose objectives manually. No generic chatbot.

In Phase 03, optional draft context contains `topic_id`, `concept_ids`, and `duration_seconds`. An empty `concept_ids` and null fields in an edit preserve unspecified selections. The response message is the summary. With configured AI, send `X-Voice-Invite` to use the provider from an approved origin. Requests without the invite use basic parsing. A session code always requires a teacher bearer token. Scoped `REQUEST_INTERVENTION` accepts a teaching budget of 1–15 minutes and optional approved focus concepts. TCP simulation commands may propose a validated setting change. Follow-up intents require a completed initial round and approved focus. When none is explicitly named, the teacher workspace can preselect an evidence-backed recommendation. The topic preview adds approved initial question text without rubrics or answers.

### Student conversation in Phase 04

`POST next` also restores the current open assignment. `PROCESSING` includes the current question so clients can poll and recover after refresh. Answer submissions accept only `CONFIRMED` or `EDITED` transcripts. The same attempt ID replays its committed receipt, and a concurrent submission returns 202 while the current turn is leased. After processing has failed or the lease expires, a newly confirmed answer may replace the unfinished attempt. A supplied `X-Voice-Invite` selects Groq on an approved origin when configured. Text without a code uses the curated basic mode. `STUDENT_ANSWER` transcription requires an owned active `assignment_id`. Student state also includes the safe `topic_title`.

## Diagnostic response (internal)
`{decision:FOLLOWUP|UNDERSTOOD|MISCONCEPTION|INSUFFICIENT, misconception_id:null|string, evidence:[{turn_index:int,quote:string}], rationale:string, followup_question_id:null|string, followup_text:null|string, suspected_prerequisite_ids:[]}`. Validate exact evidence substrings of confirmed turns, permitted IDs, no answers in follow-up (use approved templates where possible), cap lengths and counts. Method and evidence strength derived by service, not AI score. If invalid retry at most once if deadline permits, then insufficient. AI provider failure should return retryable error or clearly labelled rule mode when explicitly selected; never silently fabricate an outcome.

## Dashboard and comparison semantics
`concepts:[{concept_id,assigned_unique,assessed_unique,understood,misconception,insufficient,untested,pending,misconception_rate:null|number}]`. assessed_unique = terminal classified (understood+misconception); insufficient separate; untested = round member count minus any assignment for concept; pending = nonterminal assignment. Assigned = classified+insufficient+pending. Rate denominator classified, null if zero. Use neutral 'limited evidence' if classified <3; hide subgroup examples if group <3. Teacher sees aggregate counts even in small demo, suppress direct quotes; sanitized paraphrase only for clusters >=3. `clusters:[{concept_id,misconception_id,count,classified_denominator,description,paraphrase?,evidence_strength}]`. Count unique participants, not turns. Cross-concept double-counting not classroom total. `comparison:[{concept_id,matched_classified,before_understood,after_understood,before_misconception,after_misconception,transitions:{u_u,u_m,m_u,m_m},delta_percentage_points:null|number,before_only_classified,after_only_classified,insufficient_excluded}]`. Denominator = intersection of classified outcomes for same participant+concept. No denominator → null, not zero improvement. Round participation counts separate. No exact quote shown to teacher unless privacy policy allows; default paraphrase only.


Simulation settings are returned as `simulation: {threshold,show_misconception}` or null for other topics. An empty patch and explicitly null fields are rejected. Teacher state includes `parent_round_id` when reassessment is current. Same-operation reassessment retries normalize concept order and return the existing round state. The same operation with changed input, or any additional reassessment request, returns 409. Teacher dashboard and intervention reads can also address the initial round.

Comparison returns `{initial_round_id,reassessment_round_id,finalized,participation,comparison}`. Participation reports `initial_joined`, `reassessment_joined`, `returning_joined`, and `new_joined`. Each concept's before-only and after-only counts include participants classified in one round whose other outcome is absent or unclassified. `insufficient_excluded` counts distinct participants with an insufficient diagnosis and no classified outcome in either round for that concept. This keeps the exclusion counts disjoint. Students authorize opt-in through `POST next`. They keep their existing participant credential and receive no comparison data.

Dashboard responses add approved concept labels, explanations, status and prerequisite support counts. `state` extends round state with unique submitted and classified participant totals, pending assignments, concepts with evidence, cluster count, and provider configuration mode. `allocation_summary` groups persisted decisions by concept and reason. It omits individual events, participant identifiers, and timestamps. A null misconception rate indicates zero classified responses. Cluster paraphrases use approved content and are suppressed below three independent participants.

Intervention returns ranked `recommendations`, selected `steps`, `planned_minutes`, and `reassessment_minutes`. Optional query `concept_id` limits the plan to the selected approved focus concept. The endpoint reads actual findings and does not start any assessment. Round completion receipts are counted independently of submissions and classification.

## Phase 11 recovery extensions

| Route | Authorization | Behavior |
| --- | --- | --- |
| `POST /teacher/intent` | Existing rules. A generated draft context also requires its teacher capability. | Draft and proposal accept optional/nullable `expected_size`. Approved size is 1–1000. |
| `POST /teacher/generated-drafts` | Teacher-format bearer capability plus existing trusted-origin AI policy. | Accepts bounded `notes` and explicit `share_with_provider: true`. Returns private `topic_id`, content, provider, preview and SHA-256 revision. |
| `GET /teacher/generated-drafts/{topic_id}` | Exact draft owner | Returns that proposal, optionally previewed for repeated `objective_ids` query parameters. |
| `PUT /teacher/generated-drafts/{topic_id}` | Exact draft owner | Validates complete edited `lesson` against its current `revision`. Stale/consumed revisions return 409. Drafts expire after two hours. |
| `POST /sessions` | Existing creation capability and explicit approval | Adds `draft_revision` for private generated topics, optional `mode` (`QUICK`, `BALANCED`, `OPEN`), and `final_reflection`. Existing defaults create a curated Quick check. |
| `POST /sessions/{code}/rounds/{round_id}/assignments/{assignment_id}/answer` | Same participant and assignment | Browser sends `Prefer: respond-async`. HTTP 202 acknowledges a durable confirmed submission. A competing identifier or changed replay returns 409. The legacy synchronous path remains available. |
| `GET /sessions/{code}/rounds/{round_id}/assignments/{assignment_id}/attempts/{attempt_id}` | Same participant and assignment | Returns `PROCESSING`, `FOLLOWUP`, `COMPLETE`, or a technical `FAILED` receipt. A completed assignment can have `participant_complete: false`. |
| `POST /sessions/{code}/rounds/{round_id}/next` | Round member | May return `REFLECTION` when a configured reflection is available. Near the deadline, the scheduler can finish the check without another question. |
| `POST /sessions/{code}/rounds/{round_id}/reflection` | Same round member | Saves one confirmed text with `submission_id`, or use `POST .../reflection/skip`. |
| `GET /sessions/{code}/rounds/{round_id}/student/recap` | Same participant with membership in the requested round | Returns `WAITING`, `FINALIZING` or `READY`. Only READY contains the participant’s own approved explanations and outcomes. No raw transcript is returned. |

Preview retains `questions` and adds `question_bank` with IDs, concept, kind, canonical text and available languages. Dashboard counts unique participants and confirmed turns separately, and adds processing, failed, skipped and expired categories. `supported_clusters` counts clusters with at least three independent participants. `cluster_count` counts all observed clusters. `finalizing` is derived from durable work after submissions close. Capability responses distinguish configuration from timestamps of successful live speech/reasoning requests in the current process.

The acceptance cutoff is the server deadline or teacher end, whichever comes first. Accepted browser submissions can resolve for up to 45 seconds beyond cutoff. Reassessment waits for the initial finalization. Session deletion cancels access and cascades through the durable queue and evidence. The proxy keeps these routes same-origin and forwards inference headers only on the established inference routes and generated-draft creation.

Authorized teachers can request `POST /sessions/{code}/rounds/{round_id}/intervention/synthesis` with the same minute budget as the standard plan. This explicit action can use Gemini for curated topics with at least three independent supporting participants. Only curated actions and their aggregate counts are sent. The response contains validated approved actions and an evidence revision, or `LIMITED` without an external request. Provider failures leave the standard teaching plan available. `GET /capabilities` advertises this feature with `gemini_synthesis: true` when enabled and configured.

## Phase 11B educational reports

An accepted answer still returns 202 with `Prefer: respond-async`. Each checked turn stores an independent educational observation before a neutral follow-up or assignment completion. The observation distinguishes `UNDERSTOOD`, `PARTIALLY_UNDERSTOOD`, `MISCONCEPTION`, and `INSUFFICIENT_EVIDENCE`. Operational failures, skips, and expiry are separate. Public mode requires the configured trusted origin and uses the existing student capability for scope, with or without an invite header. Optional `basic_checking` explicitly selects curated rules. Optional `allow_gemini` authorizes that additional provider only if enabled on the server.

A confirmed reflection accepts an optional `allow_gemini` as well. Its bounded background analysis can produce distinct concept findings. Assessment closure rejects new answers, waits up to the existing 45-second grace for accepted evidence, and persists one final dashboard and one private recap per member.

Dashboard adds per-concept `partial`, `eligible`, `report_status`, automatic `narrative` and `review_plan`, optional `synthesis_note`, and a pseudonymous `evidence_matrix` when the room size permits. The recap adds the number of confirmed turns, reflection participation, unresolved checks, and approved explanations with bounded private evidence excerpts. `previous_round_id` on student state is visible only to members of that earlier round.
