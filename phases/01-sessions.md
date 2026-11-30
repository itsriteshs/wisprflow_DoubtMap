# Phase 01 — Connected teacher and student sessions

Goal: first complete multi-browser vertical slice. No AI yet. Follow ARCHITECTURE/API/PRODUCT.

## Implement
- TCP validated topic pack with stable IDs and pedagogical edges, at least the curated questions and rubric in INTELLIGENCE; Pydantic reference/DAG validation. Teacher creates draft via manual topic/objectives/duration controls; preview prerequisite closure, confirm creates lobby. Secure random code; real QR/link from current origin. Explicit start/end separate; authoritative UTC server time and deadline. Backend migration for sessions, rounds, participants, round_members, assignments/attempts/diagnoses if needed for future; capabilities hashed; idempotent create/join; validate ownership. Use current round state and minimal versioning. No account/names.
- Teacher route, lobby count, countdown after start; student joins in separate context, consent and language, token namespaced localStorage, resume same participant on refresh; show waiting/active/complete. Real API calls/polling with no overlap, backoff, refetch on focus. No fake participant count. Effective deadline even without background worker. Teacher deletion and role separation scaffold. Add E2E script, Playwright two contexts.

## Gate
Run standard commands + E2E. Create teacher session on normal desktop browser, copy join link to incognito, join, teacher count increments, reload student not duplicated, second isolated student count increments, start and both see same remaining time; end; old session cannot restart. Verify QR origin, bad code and student teacher endpoint forbidden, cross-session token denied. Restart backend and recover persisted state. Test time with injectable fake clock; duration bounds and idempotency. No secret key needed.

## Human actions
No new account. Two desktop browser contexts. If phone testing now, follow optional cloudflared HTTPS instructions in SETUP.md, no account needed, close after trusted test. Verify actual QR on phone; do not use plain LAN HTTP for mic later. Codex should report manual steps and pending phone gate. Stop after tests.
