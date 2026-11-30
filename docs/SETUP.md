# Human setup and external accounts

## Phase 00 — mandatory local tools
- Docker Desktop for Mac: https://www.docker.com/products/docker-desktop/ (choose Apple Silicon for M-series). Start app and verify `docker info` and `docker compose version`. Docker Engine/Compose alternatives acceptable. Check Docker Desktop license eligibility. Allow required network pulls. Git: `git --version`; if missing install command line tools (`xcode-select --install`) or equivalent. If using Codex CLI check `codex --version`; desktop/CLI instructions https://developers.openai.com/codex/ . Sign in to your own account if prompted. No OpenAI API key needed merely to use Codex with supported account access; confirm plan and limits in app.
- GitHub optional until release, recommended early for checkpoint: https://github.com/new . Create empty repository `doubtmap`, public when ready (no README if local repo already initialized). Authenticate via your existing Git client or `gh auth login` if GitHub CLI installed. Push reviewed files only. Never include `.env` or audio, inspect `git status` and `git ls-files` before push. Use your own actual remote URL; do not invent one. No service account needed for Postgres; runs in Docker.
- No mandatory Node/Python local installs if Docker builds/tests everything. If local developer commands are offered, clearly state setup and versions. For Playwright use official matching browser image or install browser deps; test runner optional profile, not mandatory for default startup.

## Phase 01 — phone tests
Use two isolated desktop browser contexts first (normal + private windows; separate localStorage). To test a real phone microphone use HTTPS, not `http://192.168.x.x:3000`. Optional Cloudflare Quick Tunnel for a short trusted test: install cloudflared via official docs or `brew install cloudflared` if Homebrew already installed; then `cloudflared tunnel --url http://localhost:3000`. It returns a temporary HTTPS URL; open on laptop and phone, create a fresh session from that origin, QR must resolve to that origin. No Cloudflare account/domain needed for quick tunnel. It exposes the app publicly; test keyless first, or require configured invite guard for AI, use adult volunteers, close tunnel after test. It has no uptime guarantee; do not rely on it for final live submission. Quick tunnels do not support SSE; polling chosen. If network blocked, test desktop now and report phone pending.

## Phase 02 — real speech provider (one account)
1. Go to https://console.groq.com/ and sign up/login. Open https://console.groq.com/keys and create an API key in your project. Check https://console.groq.com/docs/rate-limits and account-specific limits; free access/availability not guaranteed. Do not purchase credits or enable billing unless you explicitly choose to.
2. In local repo, copy `.env.example` to `.env` **only for full mode**. Edit with local text editor. Set `GROQ_API_KEY` to your actual key, `GROQ_STT_MODEL=whisper-large-v3-turbo`, `GROQ_LLM_MODEL=openai/gpt-oss-20b`. Set `AI_ENABLED=true` and `PUBLIC_AI_ENABLED=false` for local testing. Never paste key into Codex chat, shell history, screenshots or GitHub. `.env` gitignored. If accidentally exposed revoke immediately. Ensure `.env.example` contains only empty placeholders/defaults.
3. Run `docker compose up -d --build` (or recreate backend on env change; `docker compose up -d --force-recreate backend`). Open UI at `http://localhost:3000`; verify capability configured, then real recording. Key validation must not be prerequisite for startup. `GET /capabilities` does not expose key. Codex should implement a safe CLI/script `scripts/check-provider` or backend command that reads env internally, lists model availability and does a tiny structured-output test, reports status only, never key. Real audio smoke test via browser. If 401, check key/account; 429, wait according to provider or reduce concurrency; 400 model not supported, select available model from console and rerun tests. Do not automatically spend.
4. Browser permissions: grant microphone only on own local/test HTTPS origin; macOS System Settings > Privacy & Security > Microphone if denied. In Safari/iPhone allow website mic; user taps play for TTS. If no device Hindi/Tamil voice, use visible localized text and report limitation; do not claim native speech support on that device. No separate TTS account required initially.

## Environment contract (create .env.example)
```
GROQ_API_KEY=
GROQ_STT_MODEL=whisper-large-v3-turbo
GROQ_LLM_MODEL=openai/gpt-oss-20b
AI_ENABLED=false
PUBLIC_AI_ENABLED=false
AI_INVITE_CODE=
AI_MAX_CONCURRENT=2
AI_MAX_REQUESTS_PER_MINUTE=15
AI_MAX_REQUESTS_PER_DAY=150
AI_TIMEOUT_SECONDS=12
POSTGRES_DB=doubtmap
POSTGRES_USER=doubtmap
POSTGRES_PASSWORD=doubtmap_local_only
BACKEND_INTERNAL_URL=http://backend:8000
DATA_RETENTION_HOURS=24
APP_PORT=3000
```
Compose passes vars with `${VAR:-default}`; never `env_file: .env` required. Backend DB URL derived from DB vars (escape password correctly). Local defaults only, DB not exposed; set strong password and durable storage for hosting. `AI_INVITE_CODE` optional server-only when deliberately exposing full mode; never compare on frontend. For public full AI require invite + rate limits; if guard is not implemented disable AI on public host. Keyless mode with no credentials never calls provider; teacher/student real text fallback. If `AI_ENABLED=true` but missing key report KEY_NOT_SET. `PUBLIC_AI_ENABLED=false` deployment must keep provider disabled on public host or protected private test; cannot trust Host header alone to decide. Codex must document how local AI and public AI guard are configured and verified. Use global shared provider request cap as conservative combined budget; lower than actual account limits, adjust only after checking. Limit public session creates/joins and audio payload too. No real secrets in docs or test fixtures.

## Phase 10 — release accounts
- GitHub public repo: push reviewed main, test anonymous clone in a fresh directory. Include README, Compose, env example and docs. No secret anywhere in history; revoke if exposed. GitHub login and repo URL only required for submission.
- Optional hosted link: use existing hosting or a durable VM with Docker Compose, reverse proxy TLS and persistent volume. Check actual cost and service terms. If you do not have reliable hosting, omit live link (no penalty per rules). Do not submit temporary tunnel as reliable. Do not use Vercel alone as it cannot host this entire Compose app/database. Public link must open without login and show same app; public keyless mode explicitly labelled, live voice shown in video. No uncontrolled API spend. If user wants cloud host, Codex must explain concrete account, deployment, pricing approval and credentials before changes; no automatic purchase. Verify availability until evaluation.
- YouTube: https://studio.youtube.com/ sign in, upload MP4, public or unlisted, <=3 minutes; check link in private window. No Drive/Vimeo. Show real teacher/student interaction and real stored outcomes, no fabricated stats. Consent for recorded volunteers.
- Pitch deck: searchable PDF <=30 pages, <=10MB. Use presentation software or generate text PDF; verify text extraction. Cover problem/solution, users/market, third-party dependencies/cost/outage, launch plan. Verify any external statistics with original sources before submission; Round 1 figures not independently checked in this kit. No claim of pilot success; proposed targets only.
- Hackathon portal: extension of Round 1, DoubtMap, actual theme from dropdown (not visible in supplied screenshots, verify correct), Tamil Nadu if team based there. GitHub URL, YouTube URL, PDF, optional stable URL. Save draft first. Test everything, submit before deadline; verified submission final. Keep repo public through results/finale as applicable.
