# DoubtMap

DoubtMap is a voice-first classroom feedback prototype. Teachers create a TCP congestion-control assessment with voice commands or manual controls. Students join a timed room, answer approved questions by voice or text, and receive a follow-up when more reasoning is needed. Classroom evidence guides later questions and feeds a live teacher concept map and teaching plan. The teacher can demonstrate detected TCP misconceptions and run a follow-up check with matched before-and-after results.

## Start locally

Prerequisites are a running Docker Engine with the Compose plugin, internet access for the first build, and a free local port 3000. On macOS, start Docker Desktop and wait for its engine to start. Node.js, Python, and PostgreSQL run inside Docker.

From the repository root:

```sh
docker compose up -d --build
docker compose ps
curl -fsS http://localhost:3000/api/v1/health
```

Open [DoubtMap](http://localhost:3000/). With default settings, expect **Connected · Database ready**, **KEYLESS**, and disabled speech-to-text and reasoning. **Check again** rechecks live status. The health command returns `{"status":"ok","db":"ok"}`.

Only the frontend publishes a host port, bound to loopback. The browser uses relative `/api/v1` URLs. Next.js proxies to FastAPI over the Compose network, and FastAPI runs Alembic before starting its server. PostgreSQL uses the `db-data` named volume. `docker compose down` stops the local stack and retains the volume.

## Repository structure

| Path | Contents |
| --- | --- |
| `frontend/` | Next.js App Router, Tailwind, typed API client, same-origin proxy, and frontend tests |
| `backend/` | FastAPI routers, validated schemas, service and provider boundaries, SQLAlchemy repository, Alembic, and backend tests |
| `content/topic-packs/` | Versioned TCP and Newton topic packs with approved prerequisites and private diagnostic content |
| `tests/e2e/` | Playwright tests against an isolated Compose stack |
| `scripts/` | Container-based backend, frontend, and end-to-end infrastructure checks |
| `docs/` and `phases/` | Specifications, decisions, implementation evidence, and phase gates |

## Configuration

Compose starts with defaults defined in [the setup contract](docs/SETUP.md). An `.env` file and provider credentials are optional. [`.env.example`](.env.example) lists the configuration names and defaults.

- `APP_PORT` changes the host port. `BACKEND_INTERNAL_URL` is a server-only setting and defaults to `http://backend:8000`.
- `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` configure the local database. The bundled password is a local development default. PostgreSQL applies initialization settings when creating the volume. Changing variables alone does not change existing database users or passwords.
- The bundled DM Sans font is distributed under the [SIL Open Font License](frontend/src/app/assets/DM-Sans-OFL.txt). The illustrative classroom image is an original generated asset.
- `AI_ENABLED` defaults to `false`. The app remains usable with text input and device speech synthesis. The speech provider uses `GROQ_API_KEY` and `GROQ_STT_MODEL` on the backend. `GROQ_LLM_MODEL` selects the teacher intent model. Basic text commands are available without provider credentials. Optional `GROQ_STT_TAMIL_MODEL` selects an alternative for Tamil and Tanglish while preserving the default for other languages.
- `DATA_RETENTION_HOURS` defaults to 24 hours after completion, or 24 hours from creation for an abandoned lobby. The backend purges expired sessions on startup and periodically.
- Use `docker compose up -d` after changing a runtime setting to recreate affected containers.

## Try a classroom session

1. Open [DoubtMap](http://localhost:3000/) in Chrome and select **Start a session**. Choose **TCP congestion control**, select **Congestion avoidance**, enter **120** seconds, and optionally enter an expected size of **2**.
2. Click **Preview assessment**. Check that prerequisites such as Congestion window and Slow-start threshold appear. Click **Confirm and create lobby**. Keep the teacher tab open.
3. Use **Copy link** and paste the joining URL into a Chrome incognito window. Choose **Hindi**, check the consent box, and click **Join assessment**. Refresh the student page and confirm that the teacher count stays at **1**.
4. Open a Chrome Guest window or a different browser for the second student. Select **Join a class**, enter the teacher’s code, choose **Tanglish**, and consent. Return to the teacher tab and confirm the count is **2**.
5. Click **Start assessment**. Both students should show **Assessment in progress** and countdowns within a couple of seconds of each other. Refresh one student and verify the timer continues from the same deadline.
6. Click **End assessment**. Both students should see **The assessment has ended**. The teacher can remove the session with **Delete session** and **Confirm deletion**.

The teacher credential is kept in the original tab's session storage. Students resume using the session-specific credential in their browser's local storage. For an optional physical phone check, follow the approved temporary HTTPS approach in [SETUP.md](docs/SETUP.md#phase-01--phone-tests); create the lobby from that temporary origin before scanning its QR code.

## Create an assessment with voice commands

Open [the teacher draft](http://localhost:3000/teacher/new). Record “Check slow start and congestion avoidance for two minutes,” and confirm the reviewed transcript. Check the selected objectives, prerequisite graph, questions, and 120-second duration. Then record and confirm “Make it three minutes.” Verify the same objectives and the new 180-second duration.

Say “Yes, start,” review the proposal, and click **Confirm and create lobby**. Share the QR or joining URL with a student in a separate browser context. After the student joins, record and confirm “Begin the assessment,” then click **Confirm and start timer**. The student countdown starts at three minutes. Choose **Use text instead** to enter the same commands without a microphone. Basic parsing is available without a voice access code. You can also edit the assessment manually.

## Verify voice locally

1. Keep the stack bound to loopback. If a Groq key is missing or invalid, sign in to [Groq Console](https://console.groq.com/) and create a key under [API Keys](https://console.groq.com/keys). Keep the value in the ignored local `.env` or an existing local shell configuration. Review the account's limits before sending audio.
2. With the stack bound to loopback, set `AI_ENABLED=true`, `PUBLIC_AI_ENABLED=true`, and `AI_TRUSTED_ORIGIN=http://localhost:3000` in the ignored local configuration. The exact origin allows voice without an access code. A private hosted instance can set `PUBLIC_AI_ENABLED=false` and use a separately configured invite.
3. Run `docker compose up -d --force-recreate backend`, then `./scripts/check-provider`. Expect both configured models to be listed. This performs a model-list request. `./scripts/check-provider --structured` explicitly opts into one small completion that may use quota. Neither check verifies speech recognition.
4. In Chrome at [http://localhost:3000/teacher/new](http://localhost:3000/teacher/new), choose **Start microphone**. Approve the site’s microphone prompt. Speak “Check slow start and congestion avoidance for two minutes.” Click **Stop recording**, correct any recognition mistakes, then choose **Confirm transcript**. Check that the confirmed instruction selects the TCP objectives and shows the assessment preview. After a successful live transcription, `curl -fsS http://localhost:3000/api/v1/capabilities` should include `stt_verified: true` in the JSON response.
5. Create a TCP room with **Slow start** as the objective, join from a separate browser context, and start the assessment. In **Assessment question**, choose **Replay** if the browser offers a matching voice. Record “It doubles until packet loss happens.” Review and confirm the transcript. Expect a question about reaching the threshold without loss. Record and confirm “It continues doubling even after the threshold.” Expect a neutral acknowledgement and either another eligible question or completion.
6. Start another clip and press **Cancel**. Check that the browser microphone indicator turns off. Start a clip shortly before a 30-second round expires and confirm that recording stops and the student sees the completed screen. Repeat the real voice check in Safari on localhost to test its actual recorder output. If permission is denied, allow microphone access for the localhost site in browser settings, and enable the browser in macOS **System Settings → Privacy & Security → Microphone** if needed.

### Audio handling

- Recordings start after an explicit microphone action and last at most 20 seconds or until the round deadline. FastAPI validates WebM with Opus or Vorbis, MP4/M4A with AAC, or supported PCM WAV by decoding audio, with a 5 MiB limit.
- The browser sends multipart audio through the existing same-origin proxy to `POST /api/v1/voice/transcribe`. The backend checks voice access and scoped capability tokens before provider use, calls Groq's transcription endpoint, and rechecks student scope before returning. There is no database schema change for voice.
- Hints are sent for English, Hindi and Tamil. Hinglish and Tanglish use automatic language detection. The provider receives bounded TCP terms and leaves the result for human review. Provider quality flags are heuristics. Review, edit, and explicitly confirm the transcript, or use text.
- Clips stay in bounded temporary memory and are discarded. Teacher instructions remain in browser state. Submitted student transcripts are filtered for common contact details and saved with evidence and diagnostic outcomes in PostgreSQL. The student screen shows the question, progress, and a neutral acknowledgement. Groq processes clips and eligible confirmed responses under its own retention policy. [Groq data controls](https://console.groq.com/docs/your-data)
- The backend enforces `AI_MAX_CONCURRENT`, `AI_MAX_REQUESTS_PER_MINUTE`, `AI_MAX_REQUESTS_PER_DAY`, `AI_TIMEOUT_SECONDS`, and Groq's retry delay. These local quotas reset on backend restart, and providers may apply additional limits. `stt_verified` means a transcription succeeded during the current backend process.
- TTS uses installed browser voices when available. Indian English is preferred for English, Hindi and Tamil require a matching voice, and mixed-language playback falls back to English where appropriate. The text stays visible. Real code-switching and actual device voices require manual verification.
- Phone testing is optional. Keep public AI disabled and follow the [trusted HTTPS setup](docs/SETUP.md#phase-01--phone-tests). Use a separately approved protected configuration for full voice testing on a non-loopback origin.

## Student diagnostics without provider credentials

Create and start a fresh TCP room using the teacher's manual controls. Choose **Use text instead** on the student page. Basic checking uses curated reasoning patterns and approved follow-ups. The browser keeps the same response ID when retrying a failed submission. Refresh restores the current question from PostgreSQL. If you skip or the round expires, the student sees neutral feedback. Keep contact details and names out of classroom responses.

## Investigate evidence and plan a review

Open a fresh TCP session and leave the teacher tab on the session page. The concept map initially shows untested concepts. Have several consenting participants join in separate browser contexts and answer approved questions. The map updates when the database records decisions. Select a concept to see its classified denominator, pending assignments, insufficient responses, and participants who have yet to be assigned that concept.

The scheduler first balances coverage. Later it considers classified responses, pending work, mixed findings, emerging misconceptions, and approved prerequisite hints. A hint can lead to a question on a prerequisite. It cannot establish a finding for that prerequisite. The investigation panel shows actual reasons from saved assignment decisions. Rates describe the assessed sample under adaptive allocation. Groups smaller than three show counts with a limited-evidence label.

In **Teaching support**, enter a time from 1 to 15 minutes or use the existing microphone and transcript review. Try “I have five minutes left. What should I explain again?” You can also type the command. The server ranks approved activities from the current evidence and returns the activities that fit. Replay reads a summary from those results, where device voices are available. The teacher retains the completed dashboard after ending the assessment.

## Demonstrate a finding and check understanding again

1. Select **Slow start** when creating the assessment. After a student submits reasoning and gets any needed probe, open **Teaching support** and request a plan. A finding about doubling until packet loss or treating the threshold as a hard cap can open the TCP simulation from that plan. The model displays the independent participant count. With no compatible finding, **Open TCP simulation** shows an explicitly illustrative comparison.
2. Try “Change the threshold to eight” or “Hide the incorrect behavior” in the teacher command box. Confirm the proposed change to save it for the session. You can also use manual chart controls. Available thresholds are 4, 8, 16 and 32 segments. The no-loss model starts at one segment, doubles up to the threshold, then adds one segment per RTT. The two incorrect models keep doubling or stop growing at the threshold.
3. End the initial assessment. Choose **Check understanding again** or say “Test slow start again for one minute.” Review the concepts, duration and previous participation. Confirm to create the follow-up lobby. Students can opt in from their original browser tabs using the same credentials and language preferences.
4. Start the follow-up explicitly. Returning students receive different approved questions, prioritizing selected concepts where they were previously classified. The report compares the same participant and concept in both rounds for classified outcomes only. It shows both rates, percentage-point change, all four transitions and separate participation and exclusion counts. The report is provisional until the round ends. Prior results remain available under **Initial assessment map**.

The full workflow also works with manual controls and **Use text instead** in keyless mode. Results describe immediate matched responses. Small samples are labelled and participant identities, individual transitions and transcripts stay out of the report.

## Curriculum and privacy

- TCP congestion control has approved initial, follow-up, and alternate questions in English, Hindi, Tamil, Hinglish, and Tanglish. Existing rooms retain their original curriculum snapshots.
- Newton’s laws of motion covers net force, inertia, friction, acceleration, and action–reaction pairs. Its question bank is English. Students can still answer in their preferred language. Newton uses the same diagnosis, map, intervention and comparison workflow.
- Full AI access is loopback-only and requires the private invite. The high-level teacher views expose aggregates. Audio is processed in memory, and confirmed text can be stored as classroom evidence. The app redacts common contact details and removes a session and its dependent data on deletion or expiry. External provider processing follows the provider’s data controls.

The [Phase 09 verification and manual walkthrough](docs/TEST_RELEASE.md#phase-09-manual-microphone-and-device-check) distinguish synthetic speech, live provider execution and physical-device checks.

## Run the checks

```sh
docker compose config --quiet
./scripts/test-backend.sh
./scripts/test-frontend.sh
./scripts/smoke.sh
./scripts/test-e2e.sh
```

The backend suite runs migrations and real SQL queries against a temporary PostgreSQL volume. The frontend suite runs lint, type checking, unit tests, and a production build. The smoke test starts a separate keyless stack on an ephemeral loopback port. It checks the landing page and proxied endpoints, verifies readiness during a PostgreSQL outage, and confirms that a private database probe survives container recreation. Playwright uses separate browser contexts, an isolated backend restart, a synthetic Chromium microphone and a test-only speech provider. These automated tests do not establish real-language recognition. Docker downloads the pinned Playwright image for that test. Tests clean up their own containers and volumes.

## Troubleshooting

- If Compose cannot connect, start Docker Desktop or your Docker Engine and run `docker info`.
- If port 3000 is occupied, run `APP_PORT=3001 docker compose up -d --build` and open `http://localhost:3001/`.
- If startup stalls, inspect `docker compose ps -a` and `docker compose logs --tail=100 db backend frontend` for a database, migration, or build failure.
- If the page reports a database outage, check `docker compose ps` and retry `curl -fsS http://localhost:3000/api/v1/health` once PostgreSQL is healthy. The page’s **Check again** button refreshes system status.

See [phase progress](docs/PROGRESS.md) for the checks executed in this workspace.

## Railway deployment

The hosted layout uses a public Next.js frontend, a private FastAPI backend and persistent private PostgreSQL. See the [deployment guide](docs/RAILWAY_DEPLOYMENT.md) and [product audit handoff](docs/LIVE_PRODUCT_AUDIT_HANDOFF.md). Local Compose remains keyless by default.

## Phase 11 classroom workflow

Use **Test microphone** on the teacher or student entry page to record and listen locally. In a teacher draft, try “Check slow start and congestion avoidance for two minutes for 23 students.” Choose a mode, review the question bank and graph, approve the lobby, then start the timer. With a configured generator, **Draft a custom topic** creates an editable private proposal for explicit approval. Groq is the default generation route. Gemini is optional and disclosed before sending teacher notes.

Student responses accepted before cutoff can finish checking after the timer ends. The student sees a private recap when the round and its outstanding work are complete. The teacher’s report distinguishes checked evidence, partial coverage and checking failures. The [Phase 11 audit and gates](docs/PHASE11_AUDIT.md) document verified and deferred paths.

The optional teacher **Use Gemini with aggregate evidence** action requires both `GEMINI_ENABLED` and `GEMINI_SYNTHESIS_ENABLED` and an available backend model. It receives approved teaching actions and supported aggregate counts for the curated topics. The standard teaching plan and private student recap continue to work independently.

## Phase 11B demo

Open the teacher workspace and use **Draft a custom topic** for Newtonian motion, requesting net force, acceleration, velocity versus acceleration, and motion graphs. Review the generated graph and questions, create a lobby, and join from two separate browser contexts using its QR. Use the actual assigned questions when choosing sample responses. For a loaded-cart question, a correct response is “More mass for the same pushing force means its velocity changes more slowly.” An explicit misconception is “The cart with more mass accelerates faster under the same force.” “Force changes motion, but I’m unsure how mass affects acceleration” can support a partial finding.

After one answer, skip a follow-up or remaining question. End the room and inspect the classroom summary, scoped denominators, graph, and suggested review. Each student gets one private recap. For synthetic and live verification results, see the [Phase 11B audit](docs/PHASE11B_AUDIT.md).
