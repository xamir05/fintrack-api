FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.12-slim AS runtime

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN groupadd --system fintrack \
    && useradd --system --gid fintrack --home-dir /nonexistent \
        --shell /usr/sbin/nologin fintrack

COPY --from=builder --chown=fintrack:fintrack /app/.venv /app/.venv
COPY --chown=fintrack:fintrack app ./app
COPY --chown=fintrack:fintrack migrations ./migrations
COPY --chown=fintrack:fintrack alembic.ini ./

USER fintrack

EXPOSE 8000

CMD ["sh", "-c", "exec fastapi run app/main.py --host 0.0.0.0 --port ${PORT:-8000}"]
