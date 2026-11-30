# Phase 08 — Close feedback loop with matched reassessment

Goal: same participants, new question for same concept, honest before/after comparison. Works even if phase 07 deferred.

## Implement
- Authorized teacher creates reassessment lobby from completed initial round using selected approved focus concepts and duration; default highest ranked misconception concept, manual choice. Teacher voice START_REASSESSMENT 'Check whether they understand now; one minute' creates pending preview, confirms, then starts separate timer. Idempotent operation ID; old round immutable; one reassessment for prototype. Student current state detects new lobby/active round, keeps same token, opts in and gets new approved REASSESS question; prefer previously classified focus concepts per student, same conversation engine, no identical initial question. No old round writes; new participants allowed but excluded from matched stats. Persist round membership and results.
- Teacher comparison endpoint and chart/report: intersection by participant+concept and classified statuses; before/after counts, transitions, percentage-point difference, unmatched and insufficient separate, participation changes; null when no pairs. Show actual net changes, not causal/retention claims. Avoid presenting target stats as results. If prior simulated fixtures exist keep clearly separate from normal UI.

## Gate
Standard scripts + full E2E teacher create→join→answer→dashboard→intervention→reassess→comparison. Controlled fixture: 12 matched, 4 U/8 M before, 10 U/2 M after yields +50 pp and net decrease six; validate transitions independently, no claim exactly six corrected absent transition count. Include absent learner, new learner, insufficient before/after, zero pairs, duplicate re-assess request, old round answer rejection. Real manual flow on same student browser after intervention; actual different question, answer, chart matches stored results. Keep old data after refresh/restart. Keyless end-to-end text flow must succeed.

## Human actions
No new login. Keep original student browser context/token; use same phone/session for reassessment. Use real answers and report actual results even if no improvement. If phase 07 was skipped, use teacher explanation card. Stop after core feedback loop works.
