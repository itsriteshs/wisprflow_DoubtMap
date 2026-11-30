# Phase 03 — Teacher voice to assessment

Goal: speaking creates actual configurable assessment lobby through existing session service.

## Implement
- Structured intent parser/provider adapter; `openai/gpt-oss-20b` configurable and verified via actual model availability, strict schema if supported, validated JSON fallback. Schema in API.md, context from topic summaries/approved IDs, no state-changing model execution. Allow CREATE_DRAFT, MODIFY_DRAFT, CONFIRM_DRAFT, START_ROUND; other allowlist actions added later, unsupported clarifies. Keyless conservative parser recognizes known topic and durations + manual controls. No unknown topic invented. Duration clamp reject invalid, ask clarify. Teacher draft preview includes graph, questions without answers, objective and time edits. Voice 'yes start' confirms preview into lobby (label clearly), separate 'begin assessment' starts timer. Use real typed API calls, idempotent create, server validates state. Prevent student using teacher scoped action. AI voice response through same TTS component. Explicit confirmation for mutating actions, manual buttons fallback. No independent chat transcript disconnected from application state.

## Gate
Standard tests + E2E. Voice command → transcript → parsed TCP, objectives slow_start/avoidance, 120 sec; display prerequisite closure; voice 'make it three minutes' → 180; confirm → persisted lobby with QR, join other browser, voice 'begin assessment' (confirm as appropriate) → active timer. No duplicated lobby on double click; invalid duration/topic clarifies; prompt injection treated as text; malicious unsupported action not executed; provider bad JSON/429 explicit retry/fallback. Test keyless typed command/manual path after disabling key. Voice live test if credentials. Verify prior session/mic gates.

## Human actions
Use existing Groq key; no new login. If model unavailable inspect model list/console and choose tested supported model, update env, no spend without permission. Speak actual command and verify preview before proceeding. Stop.
