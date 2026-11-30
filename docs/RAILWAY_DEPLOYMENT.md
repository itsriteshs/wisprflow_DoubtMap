# Railway deployment

DoubtMap uses one Railway project and production environment. The public Next.js service proxies same-origin `/api/v1/*` requests to a private FastAPI service. PostgreSQL is private and has its own persistent volume. The backend alone connects to Groq. Local setup remains `docker compose up` with no credentials.

| Service | Build and runtime | Readiness |
| --- | --- | --- |
| frontend | Root directory `/frontend`, existing Dockerfile, Node 22 and Next.js standalone, `PORT=3000` | `/api/v1/health` through the private API |
| backend | Root directory `/`, Dockerfile `backend/Dockerfile`, `PORT=8000`, `BACKEND_BIND_HOST=::`, one worker | `/api/v1/health` after DB readiness and Alembic |
| Postgres | Official Railway PostgreSQL database template, private connection, dedicated volume | Backend database probe and migration |

The backend must build from the repository root because it copies `content/topic-packs/`. The frontend's runtime `BACKEND_INTERNAL_URL` is `http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:8000`. PostgreSQL's private URL is passed to the backend as `DATABASE_URL=${{Postgres.DATABASE_URL}}` using the actual database service name. The backend normalizes PostgreSQL URLs to psycopg, waits for the database and runs `alembic upgrade head` before opening its port. Migrations use the existing data and fail the release if startup cannot reach a valid schema.

Set `AI_ENABLED=true` on the backend. The live Railway site sets `PUBLIC_AI_ENABLED=true` to offer voice to all visitors on its configured origin. Private deployments can use `PUBLIC_AI_ENABLED=false`. Set `AI_TRUSTED_ORIGIN` to the exact generated frontend HTTPS origin, with no trailing slash. Configure only the backend with `GROQ_API_KEY`, a random private `AI_INVITE_CODE`, `GROQ_STT_MODEL`, `GROQ_LLM_MODEL`, and optional `GROQ_STT_TAMIL_MODEL`. The frontend receives only the backend's private address. Configure the existing concurrency and minute/day limits conservatively and keep the single backend replica. Public voice requires the exact configured origin and shares the existing request budgets. In restricted mode, the invite gates provider calls. Keyless text remains available when provider access is unavailable. Public routing belongs to the frontend alone.

Use the confirmed repository and `main` branch as the source for both services. Backend watch paths cover `/backend/**`, `/content/topic-packs/**` and `/.dockerignore`. Frontend watch paths cover `/frontend/**`. Stage production app changes on a feature branch and run the relevant checks before pushing to the live branch. Readiness distinguishes an active deployment from a successful build.

Record the known-good Git commit, application deployment IDs and Alembic revision after acceptance. Roll back application code with the last known-good deployment or a revert on the connected branch. Keep the database service and volume attached. Check migration compatibility before a backend rollback. A destructive schema downgrade requires a separate decision.

Workspace credits, service limits and restricted trial networking affect availability. A hard spending limit can stop services when reached. Consult [Railway trial and free-plan limits](https://docs.railway.com/pricing/free-plan) and [cost control](https://docs.railway.com/pricing/cost-control). Actual deployment results are recorded in [PROGRESS.md](PROGRESS.md).

## Phase 11 deployment and rollback

Phase 11 requires explicit deployment approval. Record the currently serving frontend and backend deployment IDs and source checkpoint before changing either. Take a verified PostgreSQL backup using the approved Railway project workflow. The backend build, root, private DNS and startup command stay the same. Deploy the approved commit, let the backend migrate to `0008_reflections` and pass readiness, then deploy the frontend from the same revision. Confirm same-origin `/api/v1/health`, `/api/v1/capabilities`, topic preview, QR and a disposable end-to-end room. Verify the authorized public policy from an incognito window and delete the disposable room.

Groq uses the existing bounded backend settings. For optional Gemini generation, configure `TOPIC_GENERATION_PROVIDER=gemini`, `GEMINI_ENABLED=true`, `GEMINI_MODEL` and backend-only `GEMINI_API_KEY`. Choose a stable structured-output Flash-class model confirmed in the account. Per-provider controls are `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_OUTPUT_TOKENS`, `GEMINI_MAX_REQUESTS_PER_MINUTE` and `GEMINI_MAX_REQUESTS_PER_DAY`. Groq remains the other task route. [Gemini model directory](https://ai.google.dev/gemini-api/docs/models)

For rollback, select the previous healthy frontend and backend deployments in Railway and redeploy those known artifacts. Keep the additive schema and existing PostgreSQL volume. If moving back to the old backend, first finish Phase 11 queued responses when possible. Use the backup only under the separately approved recovery procedure. The deployment, backing up production, and the post-deploy smoke belong to the authorized rollout.

Enable `GEMINI_SYNTHESIS_ENABLED=true` separately for the optional teacher summary. Default local and production behavior leaves it off without configuration. The summary routes curated aggregate evidence to Gemini only after an authorized teacher requests it. It has a separate budget and the standard teaching plan remains available when Gemini is unavailable. Phase 11 local verification used `gemini-3.5-flash-lite`.

## Phase 11B

The backend migrates through `0009_educational_analysis`. Release deploys set the same non-secret `DOUBTMAP_RELEASE_SHA` on both services. Compare `release_revision` in capabilities and the `X-DoubtMap-Frontend-Release` response header. Runtime uses the existing public AI policy and exact trusted HTTPS origin. `CLASSROOM_SYNTHESIS_PROVIDER=groq` enables the optional aggregate teaching priority with existing limits. The deployed workflow requires no voice access code. Keep Gemini unset unless explicitly configuring its optional integration.

A frontend-only hotfix can retain the verified backend when the backend source tree is identical. Record and verify each service revision individually in that case.
