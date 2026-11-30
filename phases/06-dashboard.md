# Phase 06 — Live teacher intelligence and intervention

Goal: real student evidence becomes useful teaching decisions. No seeded dashboard as live results.

## Implement
- Teacher dashboard endpoint and UI on existing session route, polling actual DB-derived aggregate counts. Interactive React Flow directed concept graph with approved edges, labeled node statuses (no color only), node selection showing classified/insufficient/pending/untested counts, misconception rate only for classified denominator. Show joined vs expected when available and complete count, pending vs assessed, evidence limitations; zero classified rate null. Stable misconception clusters by approved ID across languages. Do not expose participant IDs, raw turns, or diagnosis evidence quotes. Use reviewed safe paraphrases only when >=3 independent participants in cluster, and show limited evidence for small n. Scheduler allocation reason view from real events, no per-student identities.
- Deterministic intervention ranking from INTELLIGENCE, prerequisite hypotheses labeled as such, avoid summing concept counts as unique people, time budget and approved explanations. Teacher voice action REQUEST_INTERVENTION (e.g. five minutes), actual API result and TTS read summary, manual minutes fallback. If no evidence say no recommendation yet, not hallucinated figures. Teacher can select focus concept; route and credentials persist. No generic chatbot.

## Gate
Standard scripts + E2E. Test dashboard aggregates vs independently queried fixture rows: duplicate turns don't inflate count, distinct concept count, null rates, insufficient vs pending vs untested, small cluster suppressed, ranked evidence based intervention, no evidence empty state. Two browser test: submit student answer and observe teacher map updates within polling interval (allow network latency), correct denominator, provider mode. Teacher asks five-minute intervention; returned concepts/counts match DB and steps fit budget; keyless typed intent works. No teacher raw transcript, student dashboard endpoint denied. Verify refresh and previous features.

## Human actions
No new account. Ask consenting volunteers to complete actual diagnostic questions; verify live map changes, select nodes and speak intervention command. Do not present synthetic screenshots as actual classroom evidence. Stop.
