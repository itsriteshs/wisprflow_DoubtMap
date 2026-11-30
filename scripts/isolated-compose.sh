# Source after changing to the repository root. Never target the development project.
unset GROQ_API_KEY GROQ_STT_MODEL GROQ_STT_TAMIL_MODEL GROQ_LLM_MODEL AI_ENABLED PUBLIC_AI_ENABLED AI_INVITE_CODE AI_TRUSTED_ORIGIN
unset AI_MAX_CONCURRENT AI_MAX_REQUESTS_PER_MINUTE AI_MAX_REQUESTS_PER_DAY AI_TIMEOUT_SECONDS
unset GEMINI_ENABLED GEMINI_SYNTHESIS_ENABLED GEMINI_API_KEY GEMINI_MODEL TOPIC_GENERATION_PROVIDER
unset GEMINI_DIAGNOSTICS_ENABLED DIAGNOSTIC_PROVIDER CLASSROOM_SYNTHESIS_PROVIDER
unset DATABASE_URL BACKEND_BIND_HOST
unset POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD BACKEND_INTERNAL_URL DATA_RETENTION_HOURS APP_PORT

project="doubtmap-$(basename "$0" .sh)-$(date +%s)-$$"
export APP_PORT=0

compose() {
  docker compose --env-file /dev/null -f docker-compose.yml -p "$project" "$@"
}

cleanup() {
  result=${1:-$?}
  trap - EXIT
  if [ "$result" -ne 0 ]; then
    compose ps -a >&2 || true
    compose logs --tail=30 >&2 || true
  fi
  compose down --volumes --remove-orphans >&2 || exit 1
  exit "$result"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
