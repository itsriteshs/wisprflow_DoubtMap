FROM ghcr.io/astral-sh/uv:0.11.21 AS uv
FROM python:3.12.13-slim-bookworm AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/app/backend/.venv/bin:$PATH"
WORKDIR /app/backend
RUN groupadd --system doubtmap && useradd --system --gid doubtmap doubtmap
COPY backend/pyproject.toml backend/uv.lock ./

FROM base AS dependencies
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --no-default-groups --no-python-downloads

FROM base AS test
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --group test --no-python-downloads
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./
COPY backend/tests ./tests
COPY content/topic-packs /app/content/topic-packs
USER doubtmap

FROM base AS runtime
COPY --from=dependencies /app/backend/.venv ./.venv
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./
COPY content/topic-packs /app/content/topic-packs
USER doubtmap
EXPOSE 8000
CMD ["sh", "-ec", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log"]
