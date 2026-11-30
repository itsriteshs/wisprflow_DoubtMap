# Phase 11B — Educational intelligence and public verification

Confirmed turns and reflections receive independent findings. Exact excerpts, incomplete reasoning, misconception IDs and provenance are validated before persistence. A skipped question or failed provider request does not erase earlier findings. Round completion closes input and reports accepted work that is still processing. Once work stops, PostgreSQL stores one classroom report and one private recap per member.

The report displays observed findings for small groups without participant rows. A completed report can automatically use Groq or Gemini to select an instructional priority from its approved aggregate evidence. Core reports continue to compute locally. Gemini may inspect confirmed student text only when the operator enables the route and the student explicitly opts in. The public release defaults to Groq for student reasoning and aggregate synthesis.

The teacher approves the generated assessment, then shares the QR and starts the round. A learner can complete one turn, skip remaining prompts, and receive a meaningful private recap. The [audit](../docs/PHASE11B_AUDIT.md) records the release checks and remaining limitations.
