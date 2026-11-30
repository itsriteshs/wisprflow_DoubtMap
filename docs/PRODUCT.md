# Product requirements | DoubtMap Round 2

## Purpose
Teachers cannot individually interview an entire classroom. Silence can hide misunderstandings. DoubtMap collects private voice explanations, asks targeted non-leading follow-ups, distributes diagnostic work across learners, maps evidence to approved concept prerequisites, ranks reteaching opportunities and tests change with matched reassessment. It is not a tutor, grading system or general chatbot.

## Personas and scope
Teacher: creates a short understanding check, sees aggregate data, requests intervention and reassessment. Student: joins without an account, consents to intentional mic use, speaks in preferred language, clarifies, receives a neutral completion message. Round 2: college TCP congestion control flagship, Newton's laws as second validated topic if time permits. Engine accepts data-driven topic packs. Arbitrary topic/notes graph generation and graph editing, interactive demonstrations for all subjects, school deployment and full local inference deferred; clearly state these in deck/README. Full Round 1 is wider than prototype.

## Functional requirements
| ID | Required behavior | Phase |
|---|---|---|
| R01 | Home: enter Teacher mode or Join with session code; display current AI availability and demo/fallback limitations. | 00–01 |
| R02 | Teacher creates draft, topic pack, objectives and duration (30–300 seconds); preview approved graph and questions; modify duration/objectives; confirm; create lobby; QR and link; explicitly start timer after students join. | 01,03 |
| R03 | Students join with code/link, choose English/Hindi/Tamil/mixed language, no accounts or names; opaque session-specific participant credential; restore after refresh in same browser. | 01 |
| R04 | Teacher sees lobby count, active/completed status, authoritative server deadline; students see waiting/countdown/done. Stop recording at expiry; backend rejects late writes. | 01,05 |
| R05 | Push-to-talk with visible recording state, stop/cancel, max 20 seconds per clip, actual MIME detection, playback not required; explicit disclosure of provider; transcript displayed and editable before submit; silence/permission/network/unsupported errors; text fallback. | 02 |
| R06 | Real multilingual STT, preserve code-switching and technical terms, select actual device TTS language where available; text remains visible, no autoplay reliance. Report tested language coverage not claimed accuracy. | 02,09 |
| R07 | Teacher command allowlist: create/modify draft, confirm, start, request intervention/time, open simulator/change threshold/toggle comparison, start reassessment. Structured intent validation; invalid or ambiguous commands clarify; actions require authorized context, mutating actions confirm visibly/verbally. No arbitrary tool execution. | 03,06–08 |
| R08 | Student conversation: one question at a time, question spoken when requested or supported, no answers revealed, max two diagnostic follow-ups; preserve self-correction; transcript clarification separate from follow-ups; skip or finish; uncertain/late → insufficient evidence. | 04 |
| R09 | Diagnose only explicit reasoning against rubric and approved graph; store evidence references, classification, misconception code and provider/method; separate transcription status from diagnostic evidence strength. Never grade or assign personal score. | 04 |
| R10 | Initial balanced assignment, deterministic adaptive allocation using undercoverage, conflict, suspected prerequisite and independent verification, pending reservations, deadline. Completed follow-ups take priority over new concepts. | 05 |
| R11 | Live teacher map with node counts (unique participants per concept per round), anonymized aggregate misconception clusters, sample denominators, untested count, evidence limitations, scheduler explanation. No raw per-student conversation shown. | 06 |
| R12 | Teacher asks 'I have five minutes. What should I explain again?' Return ranked interventions with actual sample counts and approved explanation/time plan. Prerequisites are hypotheses not causality. | 06 |
| R13 | TCP no-loss validated simulator with cwnd growth/threshold, compare observed misconception when supported; voice commands modify actual parameters. | 07 |
| R14 | Reassessment of same concept using different approved question; same participants and credentials; compare only matched classified pairs, report participation and insufficient evidence separately; no causal/retention claims. | 08 |
| R15 | Resume session after refresh/network loss, retries idempotent, duplicate answers never count twice; clear unsupported/unavailable paths. | 01–09 |
| R16 | Privacy: no continuous recording, no raw audio storage, no names, aggregate examples only with group size >=3 and sanitized/paraphrased; participant identities not exposed in teacher dashboard. Session expiry/deletion; no grading. | all |
| R17 | Clean one-command startup without API keys/.env, real deterministic fallback, clear provider states. All secrets server-side. | 00–10 |

## UX routes
`/` entry; `/teacher/new` draft and command interface; `/teacher/[code]` lobby, live map, intervention and reassessment (tabs within same workspace); `/join` code input; `/student/[code]` waiting, conversation, neutral completion, reassessment. A single teacher workspace avoids disconnected screens. Unknown/expired session shows recoverable error. Separate student tokens and teacher credentials; no teacher access from student link. QR from actual current HTTPS origin + `/student/{code}`, no hard-coded localhost. For teacher refresh keep capability in sessionStorage; advise same tab/browser and offer copyable private recovery credential only if securely implemented (optional). Do not include teacher credentials in URL or QR.

## Flagship scenario (not actual test results)
Teacher says 'Check slow start and congestion avoidance for two minutes.' Preview TCP pack, confirm, lobby. 3–6 consenting adult volunteers join, choose language. Start. A: 'cwnd doubles until packet loss'; follow-up asks what happens at threshold without loss; A says still doubles → supported misconception. B gives correct growth/threshold reasoning. C says threshold is maximum window → follow-up asks if it can grow beyond 16 → supported misconception. Next available students investigate threshold instead of only balanced baseline. Teacher sees real counts, requests five-minute intervention, opens validated TCP model, changes threshold to 8 or 32 with voice. Launch reassessment of threshold; matched outcomes show before/after with denominators. Never populate fake results to reach a desired improvement.

## Nonfunctional requirements
- Responsive mobile/desktop, accessible semantic controls, visible focus, no color-only statuses, clear errors. Prioritize functionality; polish late.
- All time arithmetic server UTC, client countdown based on server deadline + server time. Requests may arrive late; don't mutate finalized evidence.
- Prototype target 3–6 concurrent voice users; test deterministic scheduling for 30+ simulated participants separately. No claim of real 40-student voice scale without load test. Target live dashboard poll ~2 sec while active, backoff on errors; suspend when hidden where possible; fetch on focus.
- Do not claim exact provider cost or SLA; free quotas can constrain concurrency. AI model selection configurable and validated. No public unlimited paid API usage. Minimize audio duration and token output.
- Default data retention 24h since session completion (or creation for abandoned sessions), purge on startup/periodic housekeeping and teacher deletion. Document provider retention policies separately; cannot guarantee third-party deletion just because app deletes audio. Prototype test with consenting adults, not children.

## Round 2 artifacts
Public GitHub; original meaningful code (~300+ lines); docker-compose.yml; .env.example; no secrets; UI opens at mapped port, startup no .env; YouTube public/unlisted <=3 min; searchable-text PDF <=30 pages and <=10MB with problem/solution, users and addressable market, provider/cost/outage risks, launch plan; optional public live URL same prototype, keep working during evaluation. Only submit once verified. Source: supplied screenshots.

## Phase 11 recovery

The teacher workflow now includes a device check, exact local recording playback, uncertainty acknowledgement, class size from instructions, and an expanded preview. With a configured generator a teacher can review and approve a custom lesson, including its questions and reasoning criteria. Curated TCP and Newton remain available in keyless mode. Students can complete early, submit an optional reflection, and see private evidence-based feedback after the round finishes checking. Within the classroom report, answered participants, completed checks, pending work and provider failures have separate meanings. The physical microphone acceptance and production deployment gates are tracked in [PHASE11_AUDIT.md](PHASE11_AUDIT.md).
