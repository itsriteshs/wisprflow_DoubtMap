# Phase 00 — Infrastructure foundation

Read AGENTS.md and all core docs. Execute only this phase. Goal: working Docker app, real DB, stable APIs, not feature mockups.

## Implement
- Inspect workspace/git and existing files; bootstrap monorepo, Next.js TS App Router, FastAPI Python, SQLAlchemy/Postgres/Alembic. Pin versions/lockfiles. Basic accessible home with Teacher/Student navigation placeholders labelled pending, provider mode status. No detailed redesign yet.
- Compose three services, frontend exposed 3000, internal backend/db, healthchecks, migration before backend readiness, DB named volume, environment defaults (SETUP.md), `.env.example`, `.gitignore`, Dockerfiles/.dockerignore, no `.env` dependency, no API keys needed. Production Next start (not default landing). Same-origin proxy forwards expected paths/headers/status and future multipart; no browser internal hostname. `GET /health` verifies database, `GET /capabilities` actual config state, `GET /topics` safe validated TCP pack summary (or clear pending until 01; don't invent it). Simple internal DB persistence smoke through a real DB table or initial sessions migration; avoid public debug write endpoint.
- Establish initial migrations for session entities or minimum versioned schema; define generated OpenAPI types or a checked typed client; uniform errors; base UI loading/error; test scripts in TEST_RELEASE. Test DB isolated. No provider calls. README startup/ports/commands. Keep docs kit.

## Gate
`docker compose config --quiet`, `docker compose up -d --build`, `docker compose ps`, `curl -fsS http://localhost:3000/api/v1/health`, scripts/test-backend.sh, test-frontend.sh, smoke.sh. Verify actual UI and DB query; restart app/DB without deleting volume and verify persisted probe/test record. No secret env (fresh test project). Record actual output/exit status. Fail if default Next page, CORS/proxy error, migrations fail or key needed. Confirm .env ignored. Do not start feature 01 if foundation fails.

## Human actions and expected result
Install/start Docker Desktop if absent, Git/Codex login if needed (SETUP.md); approve downloads/builds. Open localhost:3000, see DoubtMap landing and readiness. No Groq login yet. Optional create GitHub repo and initial reviewed checkpoint. Codex report exact links/instructions if any blocker. Stop, update progress.
