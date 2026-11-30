# Phase 11 audit and release evidence

## Baseline

The local checkout and GitHub `main` matched `c38db7d2eff14f21c76aebd609e8120da6cd9646`. Implementation is on the local `phase-11-recovery` branch. Baseline results from a clean detached worktree were 135 backend tests, frontend lint/type check/19 tests/production build, 10 Chromium tests across keyless and fixture modes, and Compose smoke.

The supplied issue report described wrong transcription on particular devices, a draft that appeared unchanged, contradictory completion, and a classroom with a submission and no classification. These reports identify symptoms. The source and isolated workflows identified causes where reproducible. `ALL ISSUES.docx` was available. The available similarly named pasted Markdown files did not contain a DoubtMap audit.

The prior Railway deployment was online on 30 November 2026. Proxied health reported `ok` with PostgreSQL ready, both curated topics were visible, and capabilities showed public AI access with a previously verified speech request in that process. Runtime limits were 2 concurrent, 10 per minute, 75 per day and a 12-second timeout. Frontend deployment `15b5b524-2bea-41c7-a0ee-eb865dcc849b`, backend `3195e78f-e7a4-48a4-882d-85123a4f8593`, and PostgreSQL `bc37365f-9e5f-4191-b996-cad2615135fe` were online. A disposable Railway baseline room admitted two unique participants, enforced teacher-only start, synchronized their deadlines and returned 410 after deletion. The public-access checkpoint is recorded as `e0019cf` in Git history. The CLI deployment records omit a Git SHA, so the exact running artifact-to-SHA mapping is unverified.

## Findings

| Finding | Baseline evidence or reproduction | Repair and validation |
| --- | --- | --- |
| A01 · P0 · Audio quality | `services/audio.py` validated length and format but accepted silent PCM. `use-recorder.ts` always used default input and discarded the clip on review. Reported device-specific substitutions have no established root cause. | Bounded decoded-signal checks, local playback, input meter and device selection, neutral unscoped prompts. Fixture codecs and small live synthesized checks exercised. Physical microphones remain a manual gate. |
| A02 · P0 · Forced editing | `voice-input.tsx` disabled confirmation whenever transcript confidence was low and the text was unchanged. | Explicit acknowledgement unlocks confirmation. Browser tests exercised playback, acknowledgement and edited confirmation. |
| A03 · P0 · Draft intent | `services/intent.py` could not extract classroom size in fallback mode. Prior live commands could return a clarification without changing the visible draft. | Same form applies validated changes. Live Groq and browser tests checked a 120-second TCP draft, 23 students, and a later 180-second edit. Unsupported courses can proceed through explicitly approved custom generation. |
| A04–A06 · P1 · Topic and preview | Curated-only catalog, initial English-only preview, and no previous size-23 acceptance proof. | Private generated drafts with revision approval, full reachable question bank, Quick/Balanced/Open, optional reflection, and persistent class size. Backend and generated browser tests exercise visibility, editing, and rejected approval. |
| A07–A08 · P0 · Student completion | Assignment receipt said thank you before the next allocation. Whole-check completion depended on `POST /next`. | Separate assignment/member completion. Backend verifies final state without another poll; Chromium checks that no thank-you appears alongside another question. |
| A09–A11 · P0 · Accepted work | Existing handler diagnosed inline under the input deadline and returned an insufficient label when validation failed. The student view unmounted at cutoff. | Browser acknowledges persisted work, reads authorized receipts, survives worker restart by lease, and finalizes accepted work after cutoff. Teacher view distinguishes failed analysis, finalization and pedagogical evidence. |
| A12 · P0 · Bursts | A two-minute room with 23 voices needs at least 46 provider calls for one transcription and one analysis per student. Configured 15/min locally and 10/min on Railway cannot support that pace. | Preview warns about the configured ceiling. Per-room queue cap, worker concurrency limits and bounded retry/backoff. Measured test bursts below. |
| A13–A15 · P1 · Allocation and evidence | Fixed two-concept cap, cluster total mislabeled as supported, and sample paraphrases unlabelled. | Added modes, classified denominators, independent count categories, supported cluster count, optional reflection counts, and privacy-safe student recaps. No individual teacher excerpts. |
| A16/A19 · P1 · Access and proxy | Public and invite-gated paths use distinct guard configuration. Earlier proxy allowed only original inference endpoints. | Public still uses no visitor code at its verified trusted origin. New AI endpoints are narrowly added to the proxy and validate origin and teacher ownership where applicable. |
| A17/A20 · P1/P0 · Language and devices | TCP has five language variants. Newton is English-only, with device-dependent TTS. Physical Safari/iPhone and authentic recordings were previously untested. | Generated topics and recap language are labelled. TCP variant tests and WebKit browser automation pass independently of hardware. |
| A18 · P1 · Browser state | Storage writes could throw and interrupt navigation or joining. | Temporary in-memory capability plus same-tab warning. WebKit test denies writes on both teacher and student and completes a reflection. |
| Additional · P0 · Cross-room and history | An answer retry or status query could be confused with a newer round; reassessment could begin with stale evidence if finalization were unresolved. | Receipt and recap scope use exact round membership and owned assignment. Reassessment waits for outstanding accepted work. Independent-context regression retains the initial report and matched figures. |
| Additional · P1 · External verification | Configured provider mode does not prove a particular inference. | Local live calls record recent success timestamps. Optional Gemini summary submits curated aggregate actions above a three-person threshold and validates its selected IDs against those actions. Standard plan depends only on PostgreSQL evidence. |

## Verification matrix

| Gate | Status and evidence |
| --- | --- |
| B01 | PASS · Automated. Clean keyless Compose, migration parity, PostgreSQL outage returns 503, volume recreation preserves data. The development database upgraded from its prior revision to `0008_reflections`. |
| B02 | PASS · Deployed baseline. HTTPS health, capabilities and catalogue verified. Exact Railway source SHA unavailable from CLI metadata. |
| B03 | PASS · Fixture and live synthetic. Local playback uploads nothing. Valid silent WAV returned 422 with no provider call. “I am eating chocolate” transcribed as spoken and produced no assessment proposal. Physical acceptance is B22. |
| B04 | PASS · Chromium fixture. Low-confidence review requires review/acknowledgement, allows unchanged confirmation, and supports edited confirmation and re-recording. |
| B05 | PASS · Browser fixture, keyless, and genuine Groq. TCP slow start and avoidance populated with 120 seconds and 23 expected. Modified duration to 180 without losing draft fields. Lobby approved separately and size survived refresh. |
| B06 | PASS for Newton and live deadlocks; other domains have no fidelity claim. Four requested deadlock concepts, 12 questions, 180 seconds, and 23 expected were checked through the local app, then approved as a real disposable lobby. |
| B07 | PASS · Automated. Cycle, bad reference, invented source field, duplicate variant, role bypass and stale revision rejected. Approved snapshot and alternate survived subsequent room operations. |
| B08/B09 | PASS · Chromium. QR and manual entry in isolated contexts, persistent membership, same round deadline and backend restart. |
| B10 | PASS for the exercised cases · Automated curated and one genuine TCP analysis. Correct, misconception, unclear and several code-mixed paths have targeted coverage. Broad linguistic precision is unverified. |
| B11/B12 | PASS · PostgreSQL and Chromium tests. Follow-ups, skip, terminal persistence, stable UUID replay, changed payload and competing submissions. |
| B13/B14 | PASS · Controlled clock and provider fixtures. Explicit end and exact deadline reject late input while preserving accepted work. Invalid evidence becomes technical failure for the queued browser path; upstream timeout and quota error paths have regressions. |
| B15 | PASS · 1/2/10/30 synthetic keyless participants, up to eight concurrent submitters. Observed receipt p50/max seconds were 0.274/0.274, 0.227/0.243, 0.899/1.254 and 2.232/2.668. Values include receipt polling and submission fan-out. No equivalent real-device capacity claim. |
| B16 | PASS · Backend aggregates checked against independent SQL, plus Chromium adaptive map and evidence view. Small groups keep illustrative paraphrases suppressed. |
| B17 | PASS · Deterministic plan, evidence-based commands and live Gemini teacher synthesis. Gemini uses authenticated, privacy-filtered aggregate actions and renders approved selections alongside the standard plan. Live and mock results are listed below. |
| B18 | PASS · Own recap ready after finalization, pending before release, wrong role denied, another participant cannot read a receipt. |
| B19 | PASS · Chromium and backend tests. Alternate questions, careful matched denominator and initial history remain available. |
| B20 | PASS · Expiry, delete, scoped replay and retention tests. Queue and reflections are children of the existing classroom lifecycle. |
| B21 | PASS · Keyless startup, fixture quota/invalid output and a successful live Gemini browser request. Account authorization and model response availability were tested separately. |
| B22 | PASS · Chromium responsive coverage and a WebKit keyless workflow at 320/390 CSS pixels with forced storage failure. NOT RUN · Actual Mac/iPhone/Android microphones and device read-aloud. |
| B23 | NOT RUN · Phase 11 is local. Production rollout and its disposable-room acceptance require separate approval. |

## Live synthesis checks

- Groq STT processed locally synthesized English, Hindi and Tamil audio. English “I am eating chocolate” and the TCP command preserved the requested meaning and duration/size. The Hindi technical token was imperfect. Tamil Turbo and the full Whisper model both preserved the intended doubling and one-per-round change in the sample. The full model had cleaner wording. One sample per language supports neither word error rate nor authentic speech accuracy.
- GPT-OSS returned the expected TCP draft (2.62 s) and duration-only change (1.71 s), produced a valid deadlocks draft after a failed initial result (1.58 s for the successful retest), and checked one accepted TCP explanation to completion (approximately 0.79 s observed receipt wait). The resulting dashboard reported one demonstrated understanding and the private recap showed that outcome. Test rooms were deleted.
- Gemini model listing authenticated successfully. The tested 2.5 candidates returned 404; other candidates returned 429 or 503. The selected `gemini-3.5-flash-lite` returned valid structured JSON and was configured in the ignored local environment. A Chromium teacher used the live synthesis action after three isolated synthetic participants submitted confirmed threshold responses in a disposable room. The app returned HTTP 200 READY in 0.97 s, displayed an approved review supported by three participants, and also returned the standard teaching plan. The room was deleted. Groq remains the local choice for transcription, diagnosis and custom curriculum generation. [Gemini structured output documentation](https://ai.google.dev/gemini-api/docs/structured-output)

## Scope and limitations

The generated editor supports all structured fields and full regeneration, with a JSON editing surface for structural edits. It does not offer selective regeneration or on-demand translations. Authentic microphone and physical read-aloud checks remain required. The report preserves aggregate-only teacher privacy and uses a shape-validated, evidence-bound Gemini plan when available. Student reflection evidence uses curated rules. A separate pedagogical mixed-outcome taxonomy, full arbitrary-language accuracy evaluation, and Gemini-written student feedback were not implemented. The synchronous v1 route retains prior timing semantics. Browser submissions use the durable queue.

## Regression commands and source review

| Command | Result |
| --- | --- |
| `./scripts/test-backend.sh` | 159 passed. Alembic upgrade and schema parity passed. One existing Starlette TestClient deprecation warning. |
| `./scripts/test-frontend.sh` | Lint, typecheck, 19 tests and production build passed. |
| `DOUBTMAP_SCREENSHOT_DIR=/tmp/doubtmap11-acceptance-screens ./scripts/test-e2e.sh` | 12 passed (8 keyless, 4 provider fixture), including Chromium/WebKit, voice review, generated-topic approval, classroom evidence and reassessment. |
| `./scripts/smoke.sh` | Keyless Compose startup, proxied health, migration, database outage and persistence verified. |
| `docker compose up -d --build --wait --wait-timeout 100` | Development database, API and frontend healthy. The app remains on localhost:3000. |
| `git diff --check` and credential scan | Clean whitespace verification. Scan of 204 Git candidates found zero configured values, common token patterns or private environment files. Frontend runtime contained no provider credentials. |

The change spans the existing voice, classroom, diagnosis and provider code and its checked TypeScript clients. New files add the response-queue, draft and reflection migrations, private generated curriculum and recap, Gemini synthesis, and the targeted backend/Playwright regressions. Runtime dependencies and lockfiles are unchanged. Public Railway is still on the prior release.

Suggested checkpoint `feat: recover DoubtMap classroom workflows and add optional Gemini synthesis`.
