# Phase 07 — Voice-controlled TCP teaching simulation

Goal: an actual interactive intervention, not generated code or separate toy page.

## Implement
- Use TCP simulation pure function and expected vectors in INTELLIGENCE. Recharts chart with correct and misconception curves, threshold controls 4/8/16/32, legend and explanatory text; no-loss simplified assumption. Select misconception model supported by actual cluster (SS_LOSS_ONLY or THRESHOLD_CAP); if not supported label comparison illustrative. If non-TCP pack or unsupported misconception show approved explanation, no arbitrary simulation code.
- Integrate teacher OPEN_SIMULATION and UPDATE_SIMULATION voice intents in same workspace; parse 'change threshold to eight', 'hide wrong behavior', 'show both'; validated typed PATCH updates persisted configuration; voice confirmation and manual control. Display actual graph updates; no LLM numerical computation. Backend validates allowed threshold and role; student cannot change config. Use actual selected topic and evidence. Provide teacher teaching steps and return to classroom map.

## Gate
Standard tests + E2E. Unit simulation vectors for thresholds 4,8,16,32 and both wrong curves, bounds; verify no packet loss assumptions text. Real voice teacher change threshold 16→8 changes values and chart and server config; hide/show comparison; refresh persists; invalid 7 rejected/clarifies; wrong role denied; no supported cluster label illustrative; no unsupported simulation. Keyless manual controls work. Verify prior map/assessment flow.

## Human actions
No new login. Speak real simulation commands and verify chart visibly changes; verify correct mathematics manually. If time scarce skip this phase with explicit decision and use explanation card before Phase 08; do not claim simulation built. Stop.
