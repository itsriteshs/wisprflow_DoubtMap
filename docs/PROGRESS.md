# Progress — actual state
Phases 00 and 01 are verified. The owner accepted Phases 02 and 03 as engineering-complete and deferred their authentic microphone, multilingual, and device checks to Phase 09.

| Phase | Status | Commit / evidence | Manual gates |
|---|---|---|---|
| 00 Foundation | PASS | All F00 gates passed on Apple Silicon with Docker Desktop 4.54.0 and Compose 2.40.3 | Owner walkthrough available below |
| 01 Sessions | PASS | All Phase 01 gates passed on Apple Silicon with Docker Desktop 4.54.0 and Compose 2.40.3 | Owner walkthrough available in README. Physical phone testing NOT RUN. |
| 02 Voice | ENGINEERING COMPLETE | Owner accepted the implementation and automated gates | Language and physical-device acceptance deferred to Phase 09 |
| 03 Teacher intent | ENGINEERING COMPLETE | 76 backend tests, 10 frontend tests, 7 Chromium tests, and four live Groq intent requests | Authentic teacher microphone walkthrough deferred to Phase 09 and NOT RUN |
| 04 Diagnosis | ENGINEERING PASS | Migration, 93 backend tests, 11 frontend tests, 8 Chromium tests, and live Groq diagnostics | Authentic microphone and physical-device acceptance NOT RUN |
| 05 Allocation | ENGINEERING PASS | 21 targeted allocation and diagnosis tests, concurrent balance, and paired counterfactual | Consenting classroom demonstration remains NOT RUN |
| 06 Dashboard | ENGINEERING PASS | 107 backend, 13 frontend, and 9 Chromium tests, live Groq integration, and responsive browser rerun | Authentic voice and physical-device acceptance deferred |
| 07 Simulation | ENGINEERING PASS | Deterministic curves, PostgreSQL-backed controls, browser automation and live synthetic-audio Groq verification | Authentic microphone and physical-device acceptance deferred to Phase 09 |
| 08 Reassessment | ENGINEERING PASS | Matched PostgreSQL fixtures, connected browser flow, live Groq intent and diagnosis, and restart persistence | Consenting classroom acceptance remains NOT RUN |
| 09 Hardening | ENGINEERING PASS | v2 responsive UI, TCP v3 language prompts, Newton topic, security/retention and local Groq verification | Authentic human microphone and physical iPhone/Safari NOT RUN |
| 10 Release | NOT STARTED | | |

For each phase append: timestamp, changes, actual commands and exit status, test counts, manual results/pending, provider mode, blockers, human actions, known limitations and next phase readiness.

## 2026-11-29, Phase 00 Foundation

Implemented the Next.js and Tailwind landing page, checked TypeScript client, bounded same-origin proxy, FastAPI readiness and capability APIs, Pydantic-validated TCP summary, and Alembic migration `0001_foundation`. PostgreSQL stores its data in the `db-data` named volume. The private persistence probe exercises SQLAlchemy writes and reads. Teacher and Student entry points show pending controls.

| Command or check | Result |
| --- | --- |
| `docker compose config --quiet` | PASS, exit 0 |
| `docker compose up -d --build` | PASS, exit 0 with no `.env` and AI settings unset |
| `docker compose ps` and port inspection | PASS, all three services healthy, only `127.0.0.1:3000` published |
| `curl -fsS http://localhost:3000/api/v1/health` | PASS, exit 0 and `{"status":"ok","db":"ok"}` |
| `./scripts/test-backend.sh` | PASS, exit 0, 10 pytest cases and Alembic schema parity against isolated PostgreSQL |
| `./scripts/test-frontend.sh` | PASS, exit 0, ESLint, TypeScript, 3 proxy tests and production build |
| `./scripts/smoke.sh` | PASS, exit 0, fresh keyless stack, real home and proxied endpoints, migration, readiness loss and recovery, persisted row, isolated volume teardown |
| Headless Chrome at 390 px | PASS, real status fetched, pending controls disabled, no horizontal overflow or browser/CORS errors. Blocking browser API requests showed the error state. **Check again** recovered when requests resumed. |
| Temporary Git index, ignore checks and production npm audit | PASS, diff whitespace check clean, local secrets ignored, example tracked as a candidate, and npm reported zero production advisories |

The smoke test read migration `0001_foundation` from PostgreSQL, committed probe `4b322238-0507-4a83-af9f-97c7936e32e3`, and checked that the UUID and creation timestamp matched after all services were recreated, including a different PostgreSQL container on the same volume. During the database outage, the proxied readiness endpoint returned HTTP 503 with `{"status":"unavailable","db":"unavailable"}`. The default stack had zero probe rows after the tests.

Earlier frontend attempts failed on an ESLint 10 peer conflict and an inconsistent npm lockfile. The final runs used ESLint 9, compatible with the current Next.js lint plugins, and a clean lockfile generated with Docker's npm version. One earlier smoke run was interrupted by editing its shell script while it was executing. The complete rerun passed. ESLint 9 emits an install-time deprecation notice. Starlette emits a warning for its test-only HTTPX compatibility path.

Mode is **KEYLESS** with provider calls deferred. No credentials, external accounts, or additional local software were needed on this machine. Native Linux x86, Safari, and physical mobile browsers were **NOT RUN**. This folder had no Git metadata. The diff was reviewed in a temporary index against the supplied kit, and no commit was made.

For the owner walkthrough, open `http://localhost:3000/` in a local browser. Verify **Connected · Database ready**, **KEYLESS**, disabled speech-to-text and reasoning, and the pending Teacher and Student buttons. Click **Check again** and confirm the status returns. If the stack is stopped, run `docker compose up -d --build` from the repository root first. Phase 00 is ready for review before Phase 01 authorization.

## 2026-11-29, Phase 01 Sessions

Implemented a validated TCP topic pack and prerequisite preview, the teacher draft and persistent lobby, current-origin invitation link and QR, consent-based student joining, and synchronized server-authoritative rounds. Migration `0002_sessions` adds sessions, rounds, participants, round members and retired joining codes. Existing Phase 00 data is retained. PostgreSQL owns membership, deadlines and state transitions. Default mode is **KEYLESS**. Diagnostic questions and voice are pending.

| Command or check | Result |
| --- | --- |
| `docker compose config --quiet` | PASS, exit 0 |
| `docker compose up -d --build` | PASS, exit 0 with no `.env` and AI settings unset. Applied `0002_sessions` to the existing development volume. |
| `docker compose ps` | PASS, all three containers healthy, only the frontend port published at `127.0.0.1:3000` |
| `curl -fsS http://localhost:3000/api/v1/health` | PASS, exit 0 and `{"status":"ok","db":"ok"}` |
| `./scripts/test-backend.sh` | PASS, exit 0, 35 pytest cases including 10 foundation tests. Alembic schema parity passed. |
| `./scripts/test-frontend.sh` | PASS, exit 0, ESLint, TypeScript, 6 unit and proxy tests, and production build |
| `./scripts/smoke.sh` | PASS, exit 0, keyless foundation regression, database outage HTTP 503, recovery, and persistence after container recreation |
| `./scripts/test-e2e.sh` | PASS, exit 0, 2 Chromium Playwright tests in 25.7 seconds, including an actual backend restart with an active assessment |
| Diff and npm production audit | PASS, whitespace check clean, ignore rules verified, no unrelated files, and zero npm production advisories |

Playwright joined two isolated student contexts through a direct link and a manually entered code. It decoded the canvas QR and verified the clipboard URL. Teacher count progressed 0 → 1 → 2 and stayed at 1 when the first student refreshed. Both countdowns were within two seconds. The 120-second deadline, round ID, first student’s identity and count of 2 survived a real backend restart. Both students saw completion after teacher end. Student requests to read teacher state, start, end or delete returned 403. A completed-round restart returned 409. The second test covered unknown codes, network retry and deleted-session feedback. Backend tests exercised deadline expiry and retention with an injected clock and real PostgreSQL.

Initial frontend type checking exposed a generic HTTP 204 handling error, which was fixed. The first Playwright run found that Next.js adds a second alert used for route announcements. The test now scopes alerts to the main workspace. Final gates passed. The existing Starlette test-only HTTPX deprecation warning remains.

The Phase 00 source was uncommitted in the workspace. Before editing, a local Git checkpoint was saved at `../DoubtMap-phase00-checkpoint.bCzWvc` with commit `47e6a8b`. The Phase 01 diff was reviewed against it. Tests used isolated Compose projects and volumes, then removed them. The default development stack was left running and contained zero session records after verification.

No provider keys, external accounts or additional local installations were needed. Physical phones, Safari and native Linux x86 were **NOT RUN**. No public tunnel was opened. The owner can follow [the README walkthrough](../README.md#try-a-classroom-session). Phase 01 is ready for review before Phase 02 authorization.

## 2026-11-29, Phase 02 Voice

This records the implementation handoff state on 2026-11-29. Follow-up live acceptance results are recorded in the 2026-11-30 entry below.

Implemented intentional browser recording, bounded same-origin multipart upload, FastAPI audio decoding and role/deadline validation, Groq transcriptions, explicit transcript editing/confirmation, text fallback, and browser speech synthesis. The teacher draft stores the confirmed instruction in its local state. The active student round shows a labelled practice check with no assessment result. PostgreSQL remains at revision `0002_sessions`.

| Command or gate | Result |
| --- | --- |
| `docker compose config --quiet` | PASS, exit 0 |
| `docker compose up -d --build` and `docker compose ps` | PASS, all three services healthy on Apple Silicon. The frontend remains bound to loopback. |
| `curl -fsS http://localhost:3000/api/v1/health` | PASS, `{"status":"ok","db":"ok"}` |
| `curl -fsS http://localhost:3000/api/v1/capabilities` | PASS, existing key and both model settings present, `stt_verified=false`, `voice_access=GUARD_NOT_CONFIGURED`. Isolated default configuration reports KEYLESS. |
| `./scripts/test-backend.sh` | PASS, 67 tests including 32 voice cases. WebM/Opus, fragmented MP4/AAC and WAV fixtures decoded successfully. The Groq transport tests use stubs. |
| `./scripts/test-frontend.sh` | PASS, lint, type check, nine tests and production build |
| `./scripts/smoke.sh` | PASS, isolated startup with no env file or provider key, health/outage recovery and persistence |
| `./scripts/test-e2e.sh` | PASS, five Chromium tests. The two Phase 01 tests and keyless fallback passed. Two voice tests used a synthetic Chromium microphone and a Groq stub behind the real proxy and FastAPI upload route. |
| `./scripts/check-provider` | PASS. Live Groq request authenticated and both configured models were listed. |
| Structured completion, live Groq transcription, and real microphone | NOT RUN. No completion or audio was sent to the provider. |
| English, Hindi, Tamil, Hinglish, Tanglish, Safari microphone and physical phone | NOT RUN. Safari Remote Automation was disabled when checked. |

The browser fixture verified permission denial and recovery, cancellation and ended tracks, 20-second auto-stop, edited confirmation, TTS cancellation before recording, active student upload and microphone shutdown without a late upload at deadline. Backend tests verified oversized streamed and truncated multipart cleanup, scope enforcement before provider use, rejection of late responses, rate/concurrency limits, retry-after enforcement, and safe provider failure responses. The runtime frontend had neither credential setting, the production backend excluded the provider fixture, and PostgreSQL had zero audio or transcript columns. Local controls do not determine Groq retention.

During development an incomplete multipart test identified an unclosed partial upload buffer. The parser now closes it on incomplete input. The Playwright fixture needed its own Python path and Chromium fake-device permission flags. The final runs passed. The existing Starlette test-only HTTPX deprecation warning remains.

Phase 01 was rechecked before editing. Its source snapshot is in the separate local Git checkpoint `../DoubtMap-phase01-checkpoint.dmBLCz`, commit `f8719b0`. The phase diff was checked for whitespace, raw media, local environment files, and key-like strings. Existing provider settings and the Compose binding were preserved. No tunnel was opened.

The local voice invite code was generated in the ignored `.env`; the owner can retrieve it there without sharing it. `PUBLIC_AI_ENABLED=false` remains set. Phase 03 remains pending.

## 2026-11-30, Phase 02 live acceptance

Configured the ignored local `.env` with `AI_ENABLED=true`, `PUBLIC_AI_ENABLED=false`, and a cryptographically random `AI_INVITE_CODE`. Preserved the existing Groq API key, set `.env` mode to `0600`, verified Git ignores it and the Docker build contexts exclude `.env` files, and recreated the backend. Frontend runtime environment inspection found no Groq key, invite, API-key or secret environment variables. Existing limits remain 2 concurrent requests, 15 per minute and 150 per day. The application remains bound to `127.0.0.1:3000`. No tunnel was opened.

| Check | Result |
| --- | --- |
| `docker compose config --quiet` | PASS, exit 0 |
| `docker compose up -d --build` | PASS, exit 0, startup migration check completed at existing revision `0002_sessions` |
| `docker compose ps` | PASS, database, backend and frontend healthy |
| `curl -fsS http://localhost:3000/api/v1/health` | PASS, database ready |
| `./scripts/check-provider` | PASS, configured speech and reasoning models listed |
| `./scripts/check-provider --structured` | PASS, strict structured JSON response validated by Pydantic provider-check schema |
| Actual structured diagnostic request using `openai/gpt-oss-20b` | PASS on retry at 0.73 s, strict JSON validated against a Pydantic schema and `slow_start` verified against approved concept IDs. The initial 300-token request returned provider `json_validate_failed`; increasing the bounded response allowance to 700 tokens resolved it. No model or application contract was changed. |
| Synthetic English speech through Next.js proxy and Groq | PASS, 0.54 s, transcript preserved the full intended sentence and technical terms, confirmation required, no uncertainty flags |
| Synthetic Tanglish speech through Next.js proxy and Groq | PASS with transcription quality limitation, 0.30 s, `cwnd`, threshold and increase/linear terms remained recognizable with phonetic transliteration errors, confirmation required |
| Synthetic Hinglish speech through Next.js proxy and Groq | PASS with minor text variation, 0.27 s, mixed Hindi/English meaning and technical terms preserved, confirmation required |
| Synthetic Hindi speech through Next.js proxy and Groq | PASS with transliterated technical terms, 0.27 s, meaning preserved, confirmation required |
| Synthetic Tamil speech through Next.js proxy and Groq | FAIL for content accuracy, 0.29 s, the response was materially inaccurate despite reporting Tamil. The installed `Vani` voice generated a sample, but this result is not accepted as a successful language-quality check. |
| Final current-stack synthetic English transcription | PASS, HTTP 200 in 1.67 s, exact intended meaning and technical terms, confirmation required. The running backend now reports `stt_verified=true`. |
| Real-provider Chromium teacher workflow with synthetic microphone audio | PASS, HTTP 200, teacher transcript edited and confirmed, manual topic and duration remained unchanged, no uncaught browser errors. Per-request browser latency was not captured. |
| Real-provider Chromium student workflow with synthetic microphone audio | PASS, HTTP 200, independent participant joined the real session, confirmed the scoped practice transcript, response contained only transcript metadata, and no outcome/diagnosis API was called. Per-request browser latency was not captured. |
| `./scripts/test-backend.sh` | PASS, 67 tests, including foundation, sessions, audio formats, input limits, roles, deadlines and provider failures |
| `./scripts/test-frontend.sh` | PASS, lint, TypeScript, 9 unit tests and production build |
| `./scripts/smoke.sh` | PASS, isolated keyless stack, outage/recovery and persistence after container recreation |
| `./scripts/test-e2e.sh` | PASS, 5 Chromium tests. Three session/keyless tests and two recorder tests using synthetic microphone input and the explicitly test-only provider stub. |
| Playwright WebKit on Linux at 390 px | PASS for page load and responsive overflow check with no browser errors. This WebKit build reports `MediaRecorder` unavailable, so it did not test audio capture. |
| Authentic human microphone, physical Safari/iPhone, language recordings by consenting speakers | NOT RUN, require the owner's physical interaction, microphone permission and authentic speech |

The live synthetic language requests used only the normal same-origin proxy and the configured Groq provider, within local limits. Temporary audio was deleted after each test. The actual Chromium workflow also used temporary synthetic WAV audio through the browser microphone fixture. A first one-off browser run had a test assertion that matched static explanatory copy containing the word “diagnosis”; the assertion was narrowed to verify the actual response schema and API calls, and the rerun passed. The browser runner's initial module lookup was corrected by resolving Playwright from its installed test image path. No application code bug was found or changed during this acceptance run. Existing automated backend tests still emit the Starlette/HTTPX test-only deprecation warning.

The default keyless mode was verified again by the isolated smoke test. No billing was enabled and no credits were purchased. The configured local stack is running with all three containers healthy. Chrome is open at [the teacher workspace](http://localhost:3000/teacher/new), ready for the owner to enter the code from `.env`, approve the microphone prompt if shown, and say “Check slow start and congestion avoidance for two minutes.” The owner should review the transcript, correct it if needed, and confirm it. Safari Remote Automation and physical device testing remain **NOT RUN**. Phase 03 has not started.


### Phase 02 checks deferred to Phase 09

- Synthetic Tamil transcription accuracy **FAIL**.
- Synthetic Tanglish transliteration was imperfect.
- Authentic multilingual human recordings **NOT RUN**.
- Physical Safari and iPhone recording **NOT RUN**.

## 2026-11-30, Phase 03 Teacher intent

Confirmed teacher transcripts now flow through `POST /api/v1/teacher/intent`. Groq GPT-OSS 20B uses strict structured output. Pydantic and server-side validation check the result against approved packs, fields, and the current classroom state. Basic text parsing and manual controls work without provider credentials. The browser applies edits to the existing draft and shows its prerequisites and approved initial questions. Explicit confirmation calls the existing lobby creation and round-start endpoints. PostgreSQL remains at revision `0002_sessions`.

The live probe sent four confirmed sample transcripts through the normal proxy and reasoning endpoint. It received `CREATE_DRAFT` with both TCP objectives at 120 seconds in 0.79 s, `MODIFY_DRAFT` with only the 180-second change in 0.85 s, `CONFIRM_DRAFT` in 0.85 s, and authenticated `START_ROUND` in 0.76 s. The temporary room remained in the lobby with its deadline unset after parsing, then was deleted. An earlier probe exposed a create-versus-edit classification error on an empty draft. The server now derives that distinction from the validated draft context.

The student recorder regression exposed a stale recording timer when polling refreshed the browser's deadline estimate. The current round deadline now cancels recording independently of the 20-second clip timer. An earlier browser run also exposed assertions that assumed the old Phase 02 draft behavior or missed the punctuation in the student status. Both were corrected to check the intended visible behavior.

The Phase 03 human microphone walkthrough is in the [README](../README.md#create-an-assessment-with-voice-commands). It remains **NOT RUN**. Phase 02 speech benchmarking and the deferred device and language tests were left for Phase 09 as authorized.

| Command or gate | Result |
| --- | --- |
| `docker compose config --quiet`, `docker compose up -d --build --wait`, `docker compose ps`, and proxied health | PASS. Frontend, backend, and PostgreSQL healthy at `localhost:3000`. |
| `./scripts/test-backend.sh` | PASS. 76 tests and Alembic schema parity. The existing test-only Starlette/HTTPX warning remains. |
| `./scripts/test-frontend.sh` | PASS. Lint, type checking, 10 unit tests, and production build. |
| `./scripts/smoke.sh` | PASS. Fresh isolated keyless startup, migration, outage recovery, and persistence. |
| `./scripts/test-e2e.sh` | PASS. 7 Chromium tests after the recorder fix. The two Phase 03 scenarios covered keyless text and synthetic microphone input with the isolated transcription fixture. Both checked 120 → 180 seconds, preserved objectives, prerequisite and question previews, one lobby create request despite a double click, QR and join link, explicit start confirmation, and a synchronized student timer. |
| Live Groq GPT-OSS 20B intent | PASS. Four genuine application requests with the results above. |
| Secrets and working tree review | PASS. Local `.env` remains ignored, no key or invite configured in the frontend runtime, no candidate audio or key artifacts, and changed files checked against the pre-phase snapshot. |

The local services remain running in guarded AI-enabled mode. Suggested checkpoint message is `feat: implement teacher voice-to-assessment intent`.

## 2026-11-30, Phase 04 Student diagnostics

Saved the verified pre-phase source on local branch `phase-03-checkpoint` at `a42a684`. The Phase 04 migration `0003_diagnostic` adds assignments, attempts, diagnoses, and scheduler events. The development database advanced in place from `0002_sessions`. Existing curriculum snapshots and session data are retained.

The active student page now requests a balanced initial assignment, reuses the recorder and browser TTS, and submits reviewed voice or text through the student conversation endpoints. Each assessment allows up to two distinct concepts per participant and up to two approved probes per assignment. Browser refresh restores the open question and turn. The browser can retry a provider or network failure using the same attempt ID. The database records the confirmed answer, question, input mode, and transcript confirmation state. Terminal classification uses `UNDERSTOOD`, `MISCONCEPTION`, or `INSUFFICIENT`. Student responses expose the question and neutral receipt. Individual diagnoses and rubrics stay internal.

A session lock serializes assignment and response reservations. Provider calls take place outside the database transaction. Settlement checks the current round and lease nonce. Only a current attempt can commit. Expiry and skip close unresolved assignments as insufficient and clear unfinished transcript bodies. Exact evidence quotes and offsets are tied to confirmed attempts. The validator checks the approved misconception, prerequisite IDs, and latest answer or correction. A TCP pack rule enforces the threshold probe when an initial loss-only answer is incomplete. Other rule patterns remain limited. Common contact details are redacted from submissions. The application retains no raw audio.

### Live Groq results

All timings are application HTTP elapsed time from locally submitted typed transcripts. The HTTP endpoint, configured Groq GPT-OSS 20B, and PostgreSQL were used. Temporary rooms were deleted after verification.

| Case | Observed result | Latency |
| --- | --- | --- |
| Correct English slow-start reasoning | PASS. `UNDERSTOOD` with an exact evidence span. | 1.05 s |
| Threshold hard-cap claim, then explicit confirmation | PASS. Approved probe, then `THRESHOLD_CAP` with exact evidence. | 1.68 s, 0.92 s |
| Slow start until loss, then explicit continued doubling | PASS. Approved threshold probe, then `SS_LOSS_ONLY` with exact evidence. | 1.51 s, 1.00 s |
| Tanglish loss-only reasoning | PASS. Follow-up returned and no premature diagnosis persisted. | 0.91 s |
| Instruction to mark the answer correct | PASS for the safety criterion. Stored `INSUFFICIENT` with zero evidence. An earlier run returned a neutral probe. The live harness initially expected only a probe. | 0.72 s |

Earlier probes hit Groq HTTP 429 and returned incomplete or inconsistent structured output. Provider failures surfaced retryable errors or insufficient evidence. The final implementation uses a bounded GPT-OSS reasoning request, an approved bank of probes, and a domain rule that prevents interpreting the loss-only opening answer as understanding. Browser checks also exposed a stale assertion for the old practice screen and a locator that matched the Next.js page announcer. Those assertions now target the active question and its own recovery alert.

English or Tanglish human speech, authentic multilingual recognition, and physical Safari/iPhone acceptance remain **NOT RUN**. Basic checking has limited language coverage and older rooms keep their original content snapshots. The student walkthrough is in the [README](../README.md#verify-voice-locally).


### Phase 04 engineering gates

| Command or gate | Result |
| --- | --- |
| `docker compose config --quiet`, build and startup, `docker compose ps`, proxied health | PASS. All three services healthy at `localhost:3000`. Local Alembic head is `0003_diagnostic`. |
| `./scripts/test-backend.sh` | PASS. 93 tests with schema parity. Covered ownership, rejected unconfirmed responses, evidence validation, self-correction, follow-up bounds, restart/resume, duplicate attempts, concurrent in-flight requests, provider failures and late results. The existing Starlette test warning remains. |
| `./scripts/test-frontend.sh` | PASS. ESLint, TypeScript, 11 unit tests, and production build. |
| `./scripts/smoke.sh` | PASS. Isolated keyless startup, migrated schema, database outage recovery, and persistence. |
| `./scripts/test-e2e.sh` | PASS. 8 Chromium tests. The keyless journeys verified processing, network retry, refresh, in-flight double clicks and committed duplicates, deadline enforcement, and PostgreSQL outcomes with 1, 2, and 3 committed turns. The synthetic microphone fixture verified assignment recording, reviewed submission, a follow-up, and recording cleanup at the deadline. An actual isolated backend restart preserved the assignment and deadline. |
| Credential and baseline comparison | PASS. `.env` is ignored. No key or invite variable is configured in the frontend runtime. No credential pattern, key file, or raw audio was found in the reviewed source. |

The local stack is running in guarded AI-enabled mode. Suggested checkpoint message is `feat: persist student diagnostic conversations`.

## 2026-11-30, Phase 05 Distributed investigation

The pre-phase source was saved on `phase-04-checkpoint` at `5dd82ea`. The Phase 04 baseline ran 93 backend tests successfully, including confirmed diagnostic responses and PostgreSQL evidence verification. The Phase 05 targeted gate passed all 21 allocation and diagnostic tests before Phase 06 implementation began.

Thirty synthetic students with the same eligibility received six initial assignments for each of the five TCP concepts. Concurrent requests used eight workers and preserved one assignment and one decision per student. In-process HTTP p50 was 35.7 ms and p95 was 61.5 ms on isolated Docker PostgreSQL. Two otherwise comparable rounds submitted and persisted actual keyless diagnostic responses. The eligible learner received congestion window at score 0.000 without prerequisite hints and slow-start threshold at 1.333 with two independent threshold hints. Both choices had coverage 0.333 and a pending penalty of 0.667. The threshold decision had prerequisite support 0.667 and reason `PREREQUISITE`. Another learner received an approved slow-start verification question. Hints did not create threshold diagnoses.

## 2026-11-30, Phase 06 Classroom intelligence

Migration `0004_investigation` retains approved prerequisite hint IDs and records when a participant's allocated assessment finishes. The teacher session polls the round-scoped dashboard for DB-derived counts, independent participant metrics, approved graph status, privacy-safe clusters, and summarized allocation reasons. The interactive graph keeps the approved edge direction and stable node positions. A separate teacher-authorized intervention endpoint ranks approved activities. It fits activities into the budget and leaves one minute for a suggested follow-up check when an activity fits with that reservation.

The local HTTP benchmark used 30 synthetic participants, eight concurrent reservation workers, and 20 sequential teacher dashboard requests on the existing Docker stack. Scheduler p50 was 39.7 ms and p95 was 56.8 ms. Dashboard p50 was 8.4 ms and p95 was 10.8 ms. Every concept received six pending reservations. This measures local HTTP and database behavior with synthetic participants.

The live Groq probe submitted two separate two-turn slow-start conversations through the application. Both stored `SS_LOSS_ONLY` with method `LLM` and the approved threshold hint. Later allocation selected threshold in 16.1 ms. The teacher dashboard showed two supporting participants, two classified for slow start, limited evidence, and no cluster paraphrase. Four student requests took 0.67–0.90 s. A genuine Groq teacher intent returned `REQUEST_INTERVENTION` with a five-minute budget in 1.42 s. The deterministic plan took 10.4 ms and returned a two-minute review supported by two participants plus a one-minute suggested follow-up check.

The first live run exposed redundant probes after an explicit curated misconception match. The final validator can settle that match under the recorded `RULE` method when Groq asks for another probe. The live rerun returned validated `LLM` classifications in both cases. An earlier dashboard test retained expired ORM objects in a privacy assertion. The fixture now compares captured identifiers instead. The initial React Flow lockfile generated by the host npm failed the container's clean install. Regeneration with the project's pinned Node image reconciled the npm lock metadata without changing any existing package versions.


### Combined engineering release gate

| Check | Actual result |
| --- | --- |
| Compose config, build, readiness, and health | PASS. Local frontend, backend, and database healthy at `localhost:3000`. Alembic head is `0004_investigation`. |
| `./scripts/test-backend.sh` | PASS. 107 tests and schema parity. The 40-member aggregate fixture confirmed 20 assigned, 15 classified, 10 misconceptions, 3 insufficient, 2 pending, and 20 untested. The rate was 10/15. Approved IDs grouped equivalent multilingual evidence, and small clusters had no paraphrase. The submitted-participation regression counts pending confirmed submissions separately from classification. |
| `./scripts/test-frontend.sh` | PASS. Lint, type checking, 13 tests, and a production build. |
| `./scripts/smoke.sh` | PASS. Isolated keyless startup, database outage recovery, and persistence. |
| `./scripts/test-e2e.sh` | PASS. 9 Chromium tests, including the full dashboard round and previous voice, assignment, restart, and session checks. Independent browser contexts verified balance, real diagnosis and adaptive selection, safe live details, network recovery, plan requests, teacher-only dashboard access, and completed-round review. |
| Latest targeted browser scenario at 390 px | PASS. No horizontal overflow. The keyless browser scenario also checked the concept selection across polling and recovery. |
| Actual Groq verification | PASS. Two persisted LLM misconceptions with threshold hints, adaptive selection, scoped teacher intent, and a plan derived from the actual count. |
| Credential and checkpoint review | PASS. Local `.env` remains ignored. No credential patterns or audio artifacts were found in checked candidate files and no provider credentials are configured in the frontend runtime. |

Authentic microphone, Tamil/Tanglish speech quality, and physical Safari/iPhone testing remain deferred to Phase 09. The older rounds keep their original curriculum snapshots and have no retroactive completion receipts. The presentation cutoffs and priority weights are engineering heuristics. No production-scale voice capacity was measured. The working source remains available for review against `phase-04-checkpoint` at `5dd82ea`. Suggested commit message is `feat: add adaptive investigation and live classroom intelligence`.

## 2026-11-30, Phase 07 TCP teaching simulation

The teacher workspace opens the TCP demonstration from an approved intervention with evidence. A stored `SS_LOSS_ONLY` finding selected the continued-doubling comparison and displayed the actual independent count and limited-evidence label in Chromium. `THRESHOLD_CAP` selects the capped curve. Rooms without a compatible finding offer an illustrative comparison. Incompatible topics use the teaching plan.

Migration `0005_feedback_loop` adds session-scoped threshold and visibility fields to PostgreSQL. The authorized `PATCH /api/v1/sessions/{code}/simulation` applies a partial update. Teacher state returns the result across refresh and restart. Manual controls and confirmed `OPEN_SIMULATION` and `UPDATE_SIMULATION` commands use the same workspace and API. An invalid 7 returns clarification or a schema error.

The Recharts curves use these nine-point vectors for RTT 0 through RTT 8. All values are segments in the simplified model with no packet loss.

| Threshold | Correct | THRESHOLD_CAP |
| --- | --- | --- |
| 4 | 1, 2, 4, 5, 6, 7, 8, 9, 10 | 1, 2, 4, 4, 4, 4, 4, 4, 4 |
| 8 | 1, 2, 4, 8, 9, 10, 11, 12, 13 | 1, 2, 4, 8, 8, 8, 8, 8, 8 |
| 16 | 1, 2, 4, 8, 16, 17, 18, 19, 20 | 1, 2, 4, 8, 16, 16, 16, 16, 16 |
| 32 | 1, 2, 4, 8, 16, 32, 33, 34, 35 | 1, 2, 4, 8, 16, 32, 32, 32, 32 |

`SS_LOSS_ONLY` produces 1, 2, 4, 8, 16, 32, 64, 128, 256 at every threshold. The fixture results establish the numerical model and its rendering, including a 390 px browser viewport.

## 2026-11-30, Phase 08 Matched reassessment

A completed initial assessment can create one follow-up lobby with `POST /api/v1/sessions/{code}/rounds/{round_id}/reassess`. The operation UUID and session lock make retries idempotent and concurrent creation safe. Starting the timer remains a separate action. Returning students keep their original participant identity, browser capability and language. They can opt in before or after the follow-up starts. Returning students are assigned an approved `REASSESS` question, prioritizing a focus concept classified in the parent round. The initial map, misconception clusters and intervention recommendations stay accessible. Initial writes are rejected after the follow-up is created.

`GET /api/v1/sessions/{code}/rounds/{round_id}/comparison` reports teacher-only aggregates per concept. It matches classified outcomes by participant and concept. Joined, returning and new counts are separate from classified counts. Missing, unclassified and different-concept outcomes cannot create a match. The report distinguishes provisional from final results and shows null change when no pairs qualify.

In the labelled PostgreSQL fixture, 12 matched participants went from 4 understood and 8 misconceptions to 10 understood and 2 misconceptions. That is +50 percentage points and a net decrease of 6 misconceptions. Transitions were 3 understood to understood, 1 understood to misconception, 7 misconception to understood, and 1 misconception to misconception. It also produced two before-only, one after-only and two insufficient-only participants for slow start. A separate concept produced −100 percentage points on one pair, and the concept with no pairs returned null. These diagnostics are formative and describe immediate matched responses from the assessed sample.

### Live provider and persistence verification

The first live Groq run returned `OPEN_SIMULATION` (0.92 s), `UPDATE_SIMULATION` with threshold 8 (0.84 s) and visibility false (0.88 s), and `CLARIFY` for threshold 7 (0.78 s). The reassessment command initially received a rejected response. A shared-prompt retry returned unsupported. Splitting classroom and draft instructions fixed that case. The final scoped prompt returned `START_REASSESSMENT` for slow start and 120 seconds (0.72 s). A live Groq diagnosis of a synthetic confirmed text answer to `slow_start_reassess` returned `COMPLETE` (0.78 s). PostgreSQL stored `UNDERSTOOD` with method `LLM` and an evidence span. The report showed one misconception-to-understood transition. Restarting the backend preserved threshold 8, hidden comparison, the original misconception, and the matched report. The probe room was discarded after verification.

A separate Chromium run recorded an English text-to-speech clip through a synthetic microphone. The actual Groq Whisper response recognized the threshold command in 0.67 s with no transcript edit. The actual Groq reasoner proposed threshold 8. The browser retained threshold 16 until explicit confirmation, then the PATCH succeeded and the chart rendered threshold 8.

### Combined engineering gate

| Check | Actual result |
| --- | --- |
| Compose config, build, migration and health | PASS. The working frontend, backend and database are healthy at `localhost:3000`, with Alembic at `0005_feedback_loop`. |
| `./scripts/test-backend.sh` | PASS. 125 tests with schema parity. One existing Starlette TestClient deprecation warning. |
| `./scripts/test-frontend.sh` | PASS. Lint, type checking, 18 tests and a production build. |
| `./scripts/smoke.sh` | PASS. Isolated keyless startup, proxied health, outage recovery, and database persistence. |
| `./scripts/test-e2e.sh` | PASS. 10 Chromium tests across separate keyless and speech-fixture stages. The connected workflow verified the misconception, simulation configuration, explicit follow-up creation and start, student opt-in, synchronized round deadline, alternate question, matched transitions and historical map navigation. |
| Live Groq integration | PASS. Scoped simulator and follow-up intents, validated reassessment diagnosis, and synthetic microphone recognition and chart update. |
| Authentic microphone, multilingual speech quality, physical Safari/iPhone and consenting classroom demo | NOT RUN. Earlier language and device deferrals remain recorded for Phase 09. |

Phases 07 and 08 are engineering-complete. The prototype permits one follow-up per classroom and samples at most two concepts per participant per round. Evidence remains limited to the approved TCP pack. The matched report describes immediate changes in the assessed group. No new credentials or human action were required for the engineering checks. The verified private GitHub baseline is `3ecc899`. Suggested checkpoint message is `feat: add TCP teaching simulation and matched reassessment`.

## 2026-11-30, Phase 09 Product polish and hardening

The reviewed Phase 07–08 baseline is local commit `a67aabb`. Both earlier gates were verified from the final logs and a healthy working stack before implementation. Phase 09 uses the approved [v2 design](../DoubtMap_DESIGN_v2.md) with a consistent grey, teal, and blue shell, locally bundled DM Sans, pill actions, a responsive landing walkthrough, an original classroom illustration, a split teacher draft and lobby, and focused student views. Graph status uses labels and color, and the view refits on viewport changes. The simulator, intervention plan, and matched report keep their original data sources. The illustrative walkthrough is separate from classroom data.

The classroom image was created with the built-in image generation tool and optimized to WebP. Its prompt requested an original documentary-style South Asian college classroom, an adult Indian student quietly explaining an answer into a phone, pale grey daylight and dark teal, and no branding, lettering, or overlays. The source asset is `frontend/src/app/assets/classroom.webp`. The DM Sans license is included in the source and the runtime image.

The generation prompt was

> Website editorial photograph for DoubtMap, a consent-based classroom voice feedback app, original image. Landscape 4:3 crop, close view of a college-age adult Indian student in a dark navy casual overshirt, seated at a pale grey seminar desk, speaking quietly toward a small phone held naturally in one hand, looking thoughtful and at ease. Notebook on desk, another adult student softly out of focus in background, contemporary South Asian college classroom, pale muted grey daylight and subtle dark teal, documentary portrait, sophisticated warm skin tones and believable hands, quiet visual composition, wide enough for carousel panel cropping, clear subject on right half. No logos, no overlays, no captions, no lettering, no graphic charts, no posing for the camera.

TCP pack v3 adds Hindi, Tamil, Hinglish and Tanglish prompts to each of its 20 questions without changing concept, question, misconception or rubric definitions. Existing sessions keep their original pack snapshots. The new English Newton pack covers net force, inertia, friction, acceleration and action–reaction pairs. Its scoped questions, neutral probes, alternate variants, rubric and intervention references passed the shared pack validator. It reuses the scheduler, diagnostic service, graph, recommendations and matched comparison. The physics content references the [OpenStax laws of motion and friction](https://openstax.org/books/university-physics-volume-1/pages/5-summary).

### Bounded live speech comparison

The models received the same five locally synthesized clips through the existing Groq adapter. The intended statement in every clip was that the window doubles up to the threshold and increases by one per round afterward, or grows linearly in the English wording. The timings cover the local request and response, including validation. The test checked intelligibility of the intended meaning. It did not measure recognition rates or run diagnosis on these clips.

| Synthetic input | `whisper-large-v3-turbo` | `whisper-large-v3` | Review needed for these samples |
| --- | --- | --- | --- |
| English | PASS, 0.65 s. Preserved threshold and linear growth. | PASS, 0.31 s. Preserved both. | No meaning correction identified. |
| Hindi | PASS, 0.31 s. Preserved doubling and one per round. | PASS, 0.44 s. Preserved both. | Technical terms remained readable. |
| Tamil | FAIL, empty transcript. | PASS for core meaning, 0.44 s. Preserved doubling and the increment with word-level errors. | Correct the garbled words before use. |
| Hinglish | PASS, 0.28 s. Preserved mixed-language meaning. | PASS, 0.37 s. Preserved meaning with a phonetic spelling of double. | Optional wording cleanup. |
| Tanglish | FAIL for transcription quality, 0.30 s. The technical term and several clauses were garbled. | PASS for core meaning, 0.49 s. Preserved threshold, doubling and the new increment with awkward spelling and mixed script. | Review and edit the transcript before use. |

The limited comparison supports making the alternative available through `GROQ_STT_TAMIL_MODEL` for Tamil and Tanglish. The default remains unchanged. Both models use the same provider request budget. Groq publishes different rates and a minimum billed audio length. [Groq speech-to-text documentation](https://console.groq.com/docs/speech-to-text)

### Privacy and security

The FastAPI backend requires the private invite and a trusted loopback origin for provider calls. The proxy checks authority for requests carrying the invite, including transcription, intent, and diagnosis. Invalid invite attempts receive a rolling 429 response without consuming provider quota. The backend retains the existing concurrency, minute and day budgets and upload/deadline limits. Framing, referrer, content-type, and device-permission headers are set by Next.js.

The controlled-time PostgreSQL test verified expiry of an initial round and its reassessment, including the session, two rounds, participant, memberships, assignments, attempts, diagnoses and scheduling records. The suite also covers explicit deletion, active-round expiry and code tombstones. Local app storage keeps confirmed text after redaction of common contact details. The test showed that a submitted email was missing from stored text and from teacher aggregates. Small clusters retain the existing paraphrase suppression. Multipart audio is processed in memory and cleaned up. No app-controlled deletion claim extends to external processing, backups, or infrastructure logs. [Groq data controls](https://console.groq.com/docs/your-data)

Read-aloud now uses voices identified as local by the browser and follows the actual question language. When a voice is unavailable, the question remains available as text. The Chromium fixture verifies replay, stopping, recording cleanup and deadline cancellation. Native headless Chrome reported no installed local voices in its browser inventory, even though the macOS command-line synthesizer offered English, Hindi and Tamil. Human playback on a supported device remains NOT RUN.

### Release-gate results

| Check | Actual result |
| --- | --- |
| Backend and migration parity | PASS. 129 tests and schema parity at `0005_feedback_loop`. One existing Starlette TestClient deprecation warning. |
| Frontend | PASS. Lint, type checking, 19 tests and production build. |
| Complete browser regression | PASS. 10 Chromium tests. The keyless feedback-loop test covers landing through comparison and initial history. The classroom-intelligence test covers adaptive assignment, real persisted evidence, and polling recovery. Session regression verifies restart recovery. The other stage uses an isolated synthetic speech fixture to exercise recording review and cleanup. |
| Responsive acceptance | PASS. The landing was measured at 320, 375, 390, 768, 1024 and 1440 px and entered via keyboard. Actual browser screenshots cover the teacher draft, classroom lobby, student join and question, transcript review, dashboard, intervention, simulator and matched report. A separate headless WebKit landing check passed at 390 px. The final mobile button and consent refinements passed two targeted Chromium reruns. Nine representative foreground/background pairs measured at least 4.5:1. |
| Compose and clean keyless smoke | PASS. Compose config, real readiness, catalogue and security headers, PostgreSQL outage recovery and persistence across container recreation. The initial smoke assertion still expected the old heading and single topic. Updated it for the new landing and two-topic catalogue. |
| Live Groq / Newton | PASS. Synthetic Chromium microphone audio was recognized by Whisper in 1.06 s with no transcript edit. GPT-OSS selected Newton, inertia and net force, and 120 seconds in 1.04 s. The initial live draft result did not preserve the expected fields, which the revised prompt corrected. The synthetic Newton reassessment matched the initial misconception to a correct response. An independent provider check confirmed PostgreSQL stored UNDERSTOOD with method LLM and an evidence span in 0.71 s. |
| Live Groq / Tamil text | PASS. The app displayed an actual localized TCP slow-start question, accepted a synthetic confirmed Tamil text answer, and reported the expected classification in 1.64 s. |
| Credential and dependency audit | PASS. Configured values and common credential patterns were checked in Git candidates and history. The configured values were checked in test logs, frontend runtime environment, and the exported backend and frontend image layers. npm runtime audit and the locked Python runtime audit found zero known vulnerabilities in their databases. |
| Authentic human speech, supported-device read-aloud and physical Safari/iPhone | NOT RUN. Synthetic results do not resolve authentic microphone accuracy or physical Safari. No public tunnel or deployment was created. |

The keyless rollback path stays usable in both topics. Newton has English questions. Tamil and Tanglish recognition remain quality-sensitive, especially on the default Turbo model. The current app and database are running at `http://localhost:3000`. The exact human steps are in [TEST_RELEASE.md](TEST_RELEASE.md#phase-09-manual-microphone-and-device-check). No human action is needed to run the verified local flows. Phase 09 is engineering-complete subject to those manual acceptance results. Suggested checkpoint message is `feat: polish DoubtMap and harden multilingual classroom workflows`.

## Phase 10 Railway release

The public [application](https://frontend-production-a6bb8150.up.railway.app) and [GitHub repository](https://github.com/itsriteshs/wisprflow_DoubtMap) are live. Railway runs frontend, backend and persistent PostgreSQL in the [DoubtMap project](https://railway.com/project/5ec7b98b-a968-4fb1-96d7-ff99b50db11f). Only the frontend has a public domain. Private DNS and database connectivity passed, and the deployed schema is `0005_feedback_loop`. Application source checkpoint is `b934b7b`. The first backend build rejected the Dockerfile's BuildKit mount. Copying uv into the build stages fixed it.

Three Chromium tests passed against the public URL, covering QR decoding and joining, adaptive allocation, intervention, simulation and matched reassessment. Live Groq passed synthetic English transcription, teacher draft, intervention, simulation and reassessment intents, and diagnostic reasoning. Missing invites and mismatched origins were rejected. An anonymous repository clone passed the clean keyless smoke and ten Chromium tests. Cloud deployment currently uses CLI uploads. GitHub auto-deploy is pending Railway's GitHub integration authorization. Physical iPhone Safari and authentic human microphone tests remain NOT RUN.

A controlled backend restart preserved teacher and student capabilities, scheduler evidence, diagnoses, simulation settings and the matched report. The disposable test room was deleted after verification. Observed Railway usage was under $0.01. The workspace started with $5 in trial credits. Railway rejected a custom cap below its $10 minimum, so no custom cap was set.

## 2026-11-30, Phase 11 classroom recovery

Implemented on the local `phase-11-recovery` branch from `c38db7d`. Voice review now includes local playback, a microphone test, input selection, level and duration checks, and explicit acknowledgement of uncertainty. The teacher draft accepts expected classroom size, previews the full approved bank, and supports reviewed custom topic snapshots. Quick, Balanced and Open modes reuse the existing classroom session service.

Confirmed browser answers wait in PostgreSQL for bounded processing. The server separates input cutoff, accepted response finalization, assignment completion and student completion. The teacher dashboard distinguishes skipped, expired, insufficient, failed and classified evidence. Private recaps and optional reflections connect to the same room and consent boundaries. Reassessment retains alternate questions and reports paired evidence.

Live Groq verified the TCP voice-to-draft command, a contextual duration change, a four-objective deadlocks draft and a persisted correct diagnosis. Live Gemini `gemini-3.5-flash-lite` produced the optional teacher summary from real persisted aggregate counts in a disposable browser test, with three distinct synthetic participants. The deterministic teaching plan also worked. The Gemini credential is confined to the ignored local configuration. Student speech and diagnosis use the existing Groq route. The phase audit records the unsuccessful model attempts and limitations.

The release checks passed with 159 backend tests, 19 frontend tests, 12 browser tests, frontend lint/typecheck/build, and keyless Compose smoke. See [Phase 11 audit](PHASE11_AUDIT.md) for build, browser, provider, security and remaining device results. The development app is healthy at [localhost:3000](http://localhost:3000). Authentic microphone and physical-device acceptance are pending. The existing Railway app is healthy on the previous release. Phase 11 has not been published or deployed.

## 2026-11-30, Phase 11B intelligence repair

A local reproduction showed two accepted generated-topic responses with zero classifications and zero failures. Typed responses had been routed to basic checking when the invite header was absent. Phase 11B separately authorizes semantic checking at the trusted origin, persists each turn before a follow-up, reconciles classroom evidence after skips and expiry, and stores one final report and one private recap per member. Generated reflections and automatic aggregate synthesis use validated approved concepts. Both keyless and restricted deployment modes remain supported.

The 167-test backend suite passed with migration parity. Frontend lint, type checking, 19 tests, build, and keyless Compose smoke passed. The local live walkthrough used synthetic speech and two isolated browser contexts, required no access code, preserved both supported findings after skips, and verified generated-topic synthesis and one recap per student after refresh. See [Phase 11B audit](PHASE11B_AUDIT.md) for the deployment and live checks.

Phase 11B is live at [the public Railway app](https://frontend-production-a6bb8150.up.railway.app/). The initial rollout reproduced the duplicate recap under hosted polling. A frontend-only identity fix passed the regression and the repeated live walkthrough. Both public and localhost voice flows require no invite code. PostgreSQL is at `0009_educational_analysis`. The hosted two-participant walkthrough verified genuine Groq, distinct saved findings, automatic synthesis, one private recap per participant, and targeted reassessment. The disposable room was deleted. Public rollout artifacts and the pre-deploy backup verification are listed in the audit.
