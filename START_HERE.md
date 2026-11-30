# DoubtMap | Codex build kit

This is a specification and implementation runbook, not an already-built or tested application. Round 2 requires a working voice-first prototype; the target is one integrated feedback loop. Source of scope: the Round 1 submission and Round 2 rules supplied by the project owner. Official deadline: 30 November 2026, 11:59 PM (assume IST; verify portal). Once verified, submission cannot be changed. Keep links working at least through 2 Dec and repo public through results or finale if shortlisted.

## First 10 minutes
1. Make a new empty local folder `doubtmap` (or use an existing repository after checking it contains no uncommitted work). Extract this kit into its root so `AGENTS.md`, `docs/`, `phases/` are visible, not nested inside an extra folder. Do not overwrite existing files without reviewing them.
2. Open that folder in Codex desktop or use your existing Codex CLI installation. Select your coding model and a workspace with terminal access. Keep normal sandbox/approval settings; approve only necessary installs, Docker operations and network calls. No need to grant unrestricted shell access.
3. In terminal check `git --version`, `docker --version`, `docker compose version`, `docker info`. On Mac, start Docker Desktop (or compatible Docker engine). You need a running daemon and working internet for pulling images. If not installed see `docs/SETUP.md`.
4. Start with the exact prompt below. Do not send all phases in one request.

```text
Read AGENTS.md, START_HERE.md, docs/PRODUCT.md, docs/ARCHITECTURE.md, docs/API.md, docs/INTELLIGENCE.md, docs/SETUP.md and docs/TEST_RELEASE.md. Inspect the workspace and existing git status. Execute ONLY phases/00-foundation.md. Follow its acceptance gate. Run the actual tests and commands, fix failures within scope, update docs/PROGRESS.md with evidence, list exact human actions and stop. Do not start Phase 01 or claim any unrun test passed. Preserve existing work and never expose secrets.
```

## After each phase
- Read Codex's report, run its listed manual steps on your laptop/phone, and check the expected outputs. If it reports a failure, fix that phase first. Do not say 'next' while required checks are red.
- Review `git diff`, status, and staged files; commit the verified change yourself (or ask Codex to commit after review). Never commit `.env`, audio or database dumps. If starting a new repo, `git init` if needed; commit the kit as the initial checkpoint. Push to your own public GitHub repository once set up.
- Send the next prompt below, substituting the actual phase filename. A fresh Codex chat is fine because the repository contains its own context. Keep a single main implementation branch to avoid incompatible changes.

```text
Read AGENTS.md and docs/PROGRESS.md; read the current specification and relevant architecture/API/intelligence/test documents. Verify the previous phase gate and inspect git status. Implement ONLY phases/NN-name.md end-to-end. Run targeted tests plus earlier regression gates. Fix failures within this phase, report actual commands/results and exact manual checks/account setup, update PROGRESS.md, and stop. Do not advance, invent evidence, overwrite unrelated work or silently change a contract.
```

If Codex gets stuck:
```text
Do not start another phase. Reproduce the current failing gate, inspect logs and request/response/database state, identify root cause, make the smallest compatible fix, rerun the failing test and previous regression checks. Report any missing credentials or manual actions without exposing their values. Update PROGRESS.md.
```

## Sequence and external actions
| Phase | Goal | You do |
|---|---|---|
| 00 | Docker and DB foundation | Docker daemon; GitHub login/repo optional now |
| 01 | Create/join/start session across devices | Two browser contexts; HTTPS tunnel optional for phone |
| 02 | Real voice recorder, transcription, TTS | Create Groq account/key locally; microphone permissions |
| 03 | Teacher voice to assessment draft + confirmation | Real voice commands, approve preview |
| 04 | Student diagnosis and follow-ups | Speak actual answers; confirm/edit transcript |
| 05 | Adaptive allocation and deadlines | Test multiple browser contexts; 3–6 adult volunteers later |
| 06 | Dashboard, concept map, intervention | Teacher checks real stored evidence |
| 07 | Simulation and voice changes | Verify TCP parameters and voice actions |
| 08 | Matched reassessment | Return with original browser tokens |
| 09 | Second topic, multilingual and UX hardening | Tamil/Hindi/Tanglish/Hinglish tests, desktop + iPhone |
| 10 | Clean release + deployment + submission | GitHub, optional hosting, YouTube, PDF, portal |

## Time-boxing
Hard priority is 00–06 and 08 (08 can run without 07 if time is tight: use the explanation card). 07 adds a strong demo moment. 09 second-topic content and UI polish are important but do not block the core. 10 is non-negotiable. Set aside the last 3–4 hours before deadline for clean-clone testing, recording, deck and portal submission; if already close to deadline cut optional scope immediately. Avoid arbitrary graph generation from uploads, local GPU inference and institutional accounts until core works. Do not spend hours on diagrams or code generation before testing the first slice. These are scope decisions, not evidence of completed work.

## References and verified constraints
- Codex persistent guidance: https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex
- Groq models / quotas: https://console.groq.com/docs/models ; https://console.groq.com/docs/rate-limits ; https://console.groq.com/docs/speech-to-text ; https://console.groq.com/docs/structured-outputs
- Docker environment defaults: https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/
- Browser microphone secure context: https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia
- Browser format probing: https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/isTypeSupported_static
- Temporary phone testing: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/

Provider availability, latency, language accuracy, cost and hosting suitability must be tested on your own account/device. No API keys have been created or validated by this kit.
