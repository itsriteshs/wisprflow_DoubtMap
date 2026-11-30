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
