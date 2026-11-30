# Phase 11B audit

## Reproduction

Started from `0eca8cb` on `phase-11-recovery`. GitHub `main` was `c38db7d`. Railway was serving frontend deployment `15b5b524-2bea-41c7-a0ee-eb865dcc849b` and backend `3195e78f-e7a4-48a4-882d-85123a4f8593`.

A disposable local generated lesson reproduced two submissions, zero classifications, zero failures and `FULL` mode. The browser answer endpoint selected the rules path for requests without the legacy invite header. Generated packs had no curated keyword rules. Phase 11 also stored a diagnosis only at the end of an assignment, so skipping a requested follow-up or reaching cutoff discarded earlier findings. Generated topics were excluded from optional synthesis. The duplicate cards did not reproduce in the initial local run. The first Railway smoke test reproduced the count growing from one to four during completion polling. The recap and the still-mounted conversation were adjacent siblings sharing the same round-only React key, so updates could retain a stale recap node. Distinct component-and-round keys now separate their identities. Exclusive phases and abortable polling keep one recap rendered after the terminal result.

## Changes

- `0009_educational_analysis` adds per-turn observations and consent flags, leased reflection work, privacy-scoped recap and classroom snapshots, and optional synthesis snapshots. Existing responses and rooms are retained.
- `services/conversation.py`, `diagnostic_reasoning.py`, `evidence.py` and `repositories/diagnostic.py` validate and reconcile findings across turns, skips, failure, and timeout. Typed answers use the same authorized reasoning route as voice.
- `services/reflection.py`, `investigation.py`, `dashboard.py`, `reports.py` and `report_synthesis.py` validate multi-concept evidence, aggregate it by unique member and concept, persist the final reports, and constrain synthesis to approved priorities.
- Teacher and student components show specific private feedback, deterministic classroom summaries, a responsive concept graph, labelled count bars, and suppressed matrix rows in small cohorts. Provider failures remain operational.
- The configured local origin is `http://localhost:3000`. The public Railway origin uses HTTPS. Both select public voice at the configured origin, so visitors do not paste an access code. Provider keys remain backend-only. Restricted and keyless modes remain supported.

## Acceptance evidence

The backend suite covers generated correct/correct, misconception/misconception and mixed pairs, a partial turn followed by a skip, zero answers, reflection analysis on two independent concepts, synthesis using generated-topic evidence, and optional Gemini fallback on invalid structured output, upstream timeout and rate limit. Phase 11 restart/lease, deadline, authorization, duplicate submission and retry regressions still apply. Browser regressions exercise one recap after refresh, the existing independent browser joins, and desktop and mobile report layouts.

The strongest observation available for each member and concept contributes once to the assessed denominator. A skip or technical failure can coexist operationally with earlier assessed evidence. Participant rows are hidden below three. Qualitative counts apply to observed answers, not the whole classroom. Targeted follow-up is based on the existing reassessment pipeline.

## Verification and operations

A production PostgreSQL custom-format backup was captured before rollout using the private service network. The archive catalog was verified in the PostgreSQL container and locally. Railway’s prior deployment IDs above remain the rollback reference. Roll back the application artifacts while retaining the additive schema and existing database volume.

Authentic microphone and physical Safari/iPhone/Android tests require a device tester. Automated voice uses synthetic audio or a fixture provider as specified. Optional Gemini diagnosis requires operator enablement, a configured model and explicit student consent. Production does not need Gemini credentials.

The teaching plan uses approved curriculum. The evidence matrix contains outcome labels and pseudonyms only. Provider output adds an optional instructional priority. Without a valid output, the complete deterministic report remains visible.

Suggested checkpoint `feat: preserve educational evidence and finalize classroom reports`.

The local verification commands were `./scripts/test-backend.sh` (167 passed, one existing TestClient warning), `./scripts/test-frontend.sh` (19 passed with lint, typecheck and production build), `./scripts/test-e2e.sh` (12 passed across Chromium/WebKit and provider fixtures), and `./scripts/smoke.sh` (keyless startup, migration, outage and DB persistence passed). The credential scan found zero matches across 212 tracked candidates. Earlier live walkthrough attempts exposed ambiguous generated-question/controlled-answer pairs, and the successful walkthrough used explicitly reviewed question variants before classification.

In a separate local opt-in check, `gemini-3.5-flash-lite` classified a synthetic paraphrase as understood. The provider and model were persisted and the finding reached the private recap. The local service was then returned to Groq-primary settings.

## Public Railway result

The deployed backend is commit `c1802e357eab4bc93cf07f3bdf9812e3f3776f7d` (deployment `ad2144c2-b78e-4b74-88d7-b43e4d975427`). Railway reports `0009_educational_analysis` as the migration head. The frontend hotfix is `9a3848487a169ff4561062f03eae7fa2e4ebc750` (deployment `fa3915f8-4100-4711-8a88-87801b2e6c93`). The hotfix changed only frontend, test, and audit files. Both runtime source revisions were verified through the proxy. The temporary SSH backup key was revoked after backup and migration verification.

The initial hosted browser smoke reproduced duplicate recap cards despite passing local tests. The hotfix was rebuilt, passed frontend lint/type check/19 unit tests/production build, and passed the targeted browser regression across three forced polling cycles and refresh. The final hosted Chromium walkthrough passed with no invite header. It used genuine Groq with synthetic teacher speech and two isolated student contexts. QR decoded to the hosted classroom. One correct motion-graph finding and one explicit acceleration misconception survived remaining skips. The final teacher report displayed both findings and an automatic review priority. Each student saw exactly one private recap through polling and refresh. The teacher opened a targeted follow-up round, and a student received an alternate question. The disposable room was deleted with HTTP 204. A foreign-origin transcription request was rejected with HTTP 403.

Local Compose remains healthy in full mode with `voice_access: PUBLIC` on `http://localhost:3000`. The public deployment uses Groq and the existing provider quotas. Optional Gemini diagnosis was independently verified locally with synthetic consented text. Authentic physical microphone and read-aloud acceptance remain unverified.
