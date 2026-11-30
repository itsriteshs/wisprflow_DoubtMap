# Phase 05 — Distributed classroom investigation

Goal: class-wide evidence affects subsequent question assignment; deterministic, testable scheduler. Do not use LLM as scheduler.

## Implement
- Replace/extend balanced allocator with coverage/conflict/prerequisite/verification/pending score and safeguards in INTELLIGENCE. Count unique participants, include reserved assignments, initial balance when no classified outcomes, prerequisite closure, one open assignment and unique concept/person/round; max 2 concepts, followups take precedence, adaptive second question only after evidence. Store score components and reason event. Choose approved question variant for suspected misconception; no diagnosis of prerequisite without actual assessment.
- Server-authoritative deadline and effective completion on poll/write, periodic sweeper optional but TTL housekeeping required before release. No new question <15s, followup <12s → insufficient when evidence missing; close recording UI at deadline; late provider result ignored, unfinished assignments insufficient, unassigned untested. Race-safe transactions and stale lease recovery. Poll student view for round changes; recover on refresh; backoff and retry without duplicates. Ensure participant membership correct for counts.

## Gate
Standard tests + E2E. 30 synthetic participants before evidence: assigned counts difference <=1. Controlled fixture with two downstream slow_start misconceptions and threshold hint: threshold prioritized for next eligible distinct student, log reason; pending assignments influence scoring, coverage safeguard. Unit tests tie, no eligible, max concepts, time cutoff, conflict and independent verification. Concurrent next from same student same assignment; concurrent distinct students no over-allocation; duplicate answer commit no double count; fake clock expiry, provider response after expiry cannot mutate; refresh resume. Manual 3–6 isolated contexts, complete first answers and observe later different questions + real reason. No requirement to speak all 30 synthetic tests. Do not claim measured 40-student voice concurrency.

## Human actions
No new login. Use several browser contexts/consenting adult testers; check your provider quotas; if rate limited reduce voice concurrency and test algorithm with text. Verify scheduling is actually response-dependent, not seeded sequence. Stop.
