# Test plan, regression gates and release

## Standard commands (Codex must implement scripts in Phase 00)
From repo root, after Docker daemon running:
```
docker compose config --quiet
docker compose up -d --build
docker compose ps
curl -fsS http://localhost:3000/api/v1/health
./scripts/test-backend.sh
./scripts/test-frontend.sh
./scripts/smoke.sh
```
Create executable scripts or documented equivalents for deterministic test setup. Backend tests use isolated test database/container, not dev data; unique ephemeral project or dedicated test DB and teardown. Frontend script runs typecheck, unit tests if present, production build. Smoke checks real home, proxied health and seeded/created DB test record roundtrip as phase appropriate. E2E via `./scripts/test-e2e.sh` from Phase 01, Playwright in matching container or local install with documented setup. Browser test uses two isolated contexts and fake/fixture provider only in tests, explicit. Do not assume local Node/Python installed. Verify scripts exit nonzero on failures. All commands must actually execute; if Docker unavailable state blocked, no fabricated output. No destructive volume deletion on user data. Tests can use unique Compose project with isolated volumes and ports. No host env key in keyless release tests: use fresh clone with no .env and explicitly unset key-related environment or force AI_ENABLED=false; verify no real provider called. Keep tests separate from default startup.

## Test matrix
| ID | Test and expected behavior | Phase |
|---|---|---|
| F00 | Fresh no-env Compose builds; 3000 shows actual DoubtMap; readiness true; backend DB migration and persisted health probe/record; restart preserves data; no external calls. | 00 |
| S01 | Teacher creates lobby; QR resolves correct origin; join two independent browser contexts; counts update; same token restores; invalid code/role rejected; student cannot start/read teacher dashboard; deadline starts only on teacher start. | 01 |
| V02 | Real mic permission, record, stop, inspect transcript; WebM and Safari MP4; stop tracks; denied/unsupported, empty/silence, cancel, size cap, 429/timeout, no-key; no audio persisted; TTS voices/replay; text input works. | 02 |
| T03 | 'Check slow start and congestion avoidance for two minutes' → preview correct IDs/120s, not active; change duration, confirm lobby, start; unsupported topic clarifies; malicious transcript cannot invoke arbitrary action; retry same create token idempotent. | 03 |
| D04 | Known misconception first ambiguous → approved followup → explicit misconception; correct reasoning → UNDERSTOOD; self-correction → not stale misconception; vague → insufficient; max 2 probes; invalid JSON/ID/evidence → rejected; skip; student never sees classification or answer key. | 04 |
| A05 | 30 synthetic balanced assignments before evidence; comparable rounds with actual submitted keyless answers verify the threshold-hint counterfactual; pending counted; concurrent next/answer races idempotent; timeout/finalize; late provider result rejected; no new Q near deadline; stale lease retries. | 05 |
| M06 | Real dashboard matches SQL rows, unique students not turns, denominator and untested correct, no zero-denominator rate, group suppression, ranked intervention, voice time plan; poll changes after another browser answer; static graph layout survives polling, recovery and a 390 px viewport. | 06 |
| G07 | No-loss TCP math correct across thresholds; voice update actually changes config and charts; compare wrong model only when supported or labelled illustrative; invalid value rejected; reload retains config. | 07 |
| R08 | Initial outcomes immutable; new distinct question; same credentials; matched intersection, transitions and delta; new/absent/insufficient students excluded; no pairs null; old round rejects writes; duplicate reassess operation id returns same round. | 08 |
| H09 | Two topic packs without changes to algorithm; English/Tamil/Hindi/Tanglish/Hinglish actual sample report; phone mic HTTPS; refresh/retry; privacy deletion, TTL, no teacher raw transcripts; keyboard and responsive UI. | 09 |
| X10 | Clean anonymous clone no .env, build/start/health; keyless full text loop; real voice loop on configured local/test HTTPS; video <=3 min; searchable deck <=30 pages <=10MB; public repo/video; optional live URL reachable without login. | 10 |

## Manual real voice evaluation matrix
Record with consenting adult volunteers only; do not save audio files or names in repo. Report expected meaning, recognized transcript (sanitized), whether edit needed, whether followup relevant, elapsed seconds, actual diagnostic outcome and teacher review. Test English correct and misconception, Tanglish 'cwnd double aagum, packet loss varaikkum', Tamil/Hindi equivalent meaning, Hinglish, silence, technical acronym, self-correction, ambiguous phrase, noisy room, denied permission, network interruption. For each mark pass/fail/pending; do not claim high precision/recall without proper labeled evaluation. Use 3–6 real users within actual rate limits; run 30 synthetic text scheduler cases separately. If translation/voice fails, report tested limitations honestly. Provider stubs and fixture audio only for automated tests labelled as such. Browser TTS locale availability must be verified on target device. Recheck no audio persisted in app logs/uploads/db.

## Release checklist
- [ ] Public repo contains original substantial code, license/attributions, README, `.env.example`, `docker-compose.yml`, migrations, lockfiles, tests and exact startup instructions.
- [ ] No required .env file; no real keys in history, image layers, frontend bundles, screenshots or logs. Inspect git and use secret scanner if available; do not print secrets. Revoke compromised keys.
- [ ] Fresh directory clone from public URL, run `docker compose up` (also `up --build` on fresh clone) and open mapped port 3000. No secrets; no frontend-only mock; keyless workflow with text actually persists results. Default starts without GPU and provider account. Verify DB persists on restart. Ask friend to clone/start on different machine if possible. Record actual environment and logs.
- [ ] Test full mode with key on trusted local/HTTPS origin, real speech and real backend outcomes. No fabricated demo metrics. If no tested voice mode, prototype not yet voice-first compliant even if Docker starts.
- [ ] Confirm public live URL only if stable, same prototype, public landing reachable without login; no uncontrolled paid AI; no temporary tunnel reliance. Keep working until evaluation. Optional, never risk core submission.
- [ ] YouTube public/unlisted, <=3 minutes, verify private/incognito link. Keep usable through evaluation.
- [ ] Pitch deck PDF <=30 pages, <=10 MB, selectable/extractable text; verify problem/solution, users + addressable market, dependency costs/risks/fallbacks, launch plan. Use actual verified stats and cite sources; proposed metrics labeled targets. Explain prototype vs future scope.
- [ ] Submission portal correct project, Round 1 extension, actual theme and state, repo/video/PDF, optional stable link. Save draft, review, submit once. If link validation returns draft fix before deadline; do not assume Docker failure allows resubmit. Keep repo public through results/finale.

## 3-minute video storyboard (target 2:50)
0:00–0:15 hook: silent classroom, teacher doesn't know why. 0:15–0:35 teacher speaks real command; show preview/lobby. 0:35–0:50 scan/join from phone. 0:50–1:25 student voices (English/Tanglish if tested), real transcript confirmation, non-leading followup. 1:25–1:50 dashboard + scheduler reason and sample count. 1:50–2:15 teacher asks intervention; simulation parameter change. 2:15–2:40 reassess same student, actual result; if no improvement, show truthful result. 2:40–2:50 difference and pilot next steps. Use editing to shorten waiting, do not misrepresent replay as live; label any synthetic dataset. No need to show 40 students. Never show credentials or identifiable learner data.

## Deck outline (8–10 slides, all essential points in text)
1 title and one-line value proposition; 2 problem and evidence with verified source notes; 3 product user journey; 4 distributed graph-aware investigation and evidence safeguards; 5 actual prototype and measured tests vs future features; 6 users and market (schools/colleges, realistic reachable subset; no double counting, cited population stats); 7 dependencies and risks (Groq model quotas/pricing, device TTS, keyless fallback, migration to local models future, privacy); 8 launch (pilot 10 classrooms/400 students proposed, partnerships, 4-week evaluation, adoption goals conditional); 9 impact and next steps, no fabricated outcomes; 10 optional architecture/test evidence. Use searchable text; no infographic-only slides.

## Phase 07 and 08 regression coverage

- The frontend TCP vector tests cover nine points for each of the four supported thresholds and both misconception models, including invalid input.
- The PostgreSQL suite checks teacher-only settings, partial updates, session isolation, concurrent reassessment creation, replay conflicts, preserved identities, explicit enrollment, alternate questions, initial history and comparison privacy. Its labelled synthetic aggregate fixture demonstrates all four transitions, a +50-point matched result, a negative result and a null denominator.
- The Chromium feedback-loop test runs with separate teacher and student contexts. It submits text through the real app, opens the demonstration from a persisted misconception, confirms setting changes, checks refresh and mobile-width layout, creates and starts a follow-up separately, and verifies the new question and matched report. The synthetic microphone fixture and live Groq checks are reported separately in [PROGRESS.md](PROGRESS.md).

## Phase 09 manual microphone and device check

Use a fresh test room and consenting adults. Keep the private voice access code out of screenshots and URLs. Use separate teacher and student browser contexts.

1. Open [DoubtMap locally](http://localhost:3000/). In **Start a session**, enter the existing private voice access code. Say “Check slow start for two minutes.” Review the transcript, correct it if needed, verify slow start and the 120-second duration, then confirm the lobby.
2. Open the joining link in the first student’s separate browser context, choose Tanglish and consent. Start the assessment. The first question should ask how cwnd changes during slow start. Use **Replay** if a local device voice appears.
3. Enter the private voice access code in the student view. For a controlled misconception example, say “cwnd packet loss varikkum double aagum.” Confirm the transcript. For a neutral follow-up on reaching the threshold without loss, say “Threshold-ai reach pannina piragum cwnd double aagum.” Review and confirm. Check that the teacher sees only aggregate misconception evidence.
4. End the round. In Teaching support say “What should I explain again? I have five minutes.” Open the suggested simulation. Say “Change the threshold to eight” and confirm the change.
5. Say “Test slow start again for one minute.” Confirm the follow-up lobby, opt in from the original student tab, then start the timer. On the alternate question, an example Tamil answer is “இரண்டிலிருந்து நான்கு, அடுத்து எட்டு. அந்த அளவை அடைந்த பிறகு ஒவ்வொரு சுற்றிலும் ஒன்று மட்டும் கூடும். ஆகவே அடுத்தது ஒன்பது.” The original participant keeps the first language preference. Use a separate Tamil-preference test room if verifying the Tamil STT hint or the Tamil question and voice.
6. Record expected and recognized meaning, transcript edits, follow-up relevance, outcome, and observed latency. Keep the data sanitized and record PASS, FAIL or NOT RUN. The report should reflect the actual confirmed reasoning, including insufficient or unchanged outcomes.
7. For iPhone Safari, use a trusted HTTPS origin and a fresh test room from that origin. Verify the QR link, consent, microphone permission, Safari recording format, review, replay if available, timeout and follow-up. Any temporary tunnel requires explicit approval. An emulated viewport or headless WebKit result is separate evidence.

Use `DOUBTMAP_SCREENSHOT_DIR=/absolute/screenshot-directory ./scripts/test-e2e.sh` to save screenshots of the keyless browser scenario and the masked synthetic transcript review. The test checks the landing page at 320, 375, 390, 768, 1024 and 1440 px and captures working assessment screens from disposable test rooms.

## Phase 11 physical microphone walkthrough

For Mac Chrome, Mac Safari, iPhone Safari and Android Chrome, open the authorized HTTPS classroom origin or use localhost on the Mac. Open **Test microphone** from the teacher draft or student join screen. Allow microphone access, select the intended device, watch the input level, record a phrase, stop and listen locally. Reconnect Bluetooth or change the default during a second attempt; there should be a recoverable error for an ended track.

In an authorized voice-enabled room, record “I am eating chocolate,” the TCP command with “23 students,” and an authentic Tamil, Hindi or code-mixed explanation. Compare the captured audio to the words, inspect the detected language, try confirming an uncertain transcript as-is and then edit a separate take. Compare a quiet/blank take, background the tab during recording, verify keyboard navigation and confirm the microphone stops. The tester records device/browser, outcome and sanitized error code only. Consented checks with another person on an independent browser context verify membership and the shared countdown.

See [PHASE11_AUDIT.md](PHASE11_AUDIT.md) for the automated, live-provider and device results. Use `DOUBTMAP_SCREENSHOT_DIR=/absolute/path ./scripts/test-e2e.sh` for browser visual evidence from isolated test rooms.
