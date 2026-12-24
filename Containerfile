# anthology-source-streamrip – GPL-3.0-only (streamrip)
#   podman build -t anthology-source-streamrip -f Containerfile .

FROM docker.io/library/python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /src

# Dependencies first for layer caching. streamrip lists its test tools as dependencies; the
# service does not need them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project \
    --no-install-package pytest --no-install-package pytest-asyncio --no-install-package pytest-mock

COPY README.md LICENSE ./
COPY anthology_source_streamrip ./anthology_source_streamrip
RUN uv sync --frozen --no-dev --no-editable \
    --no-install-package pytest --no-install-package pytest-asyncio --no-install-package pytest-mock


FROM docker.io/library/python:3.12-slim

LABEL org.opencontainers.image.title="anthology-source-streamrip" \
      org.opencontainers.image.licenses="GPL-3.0-only" \
      org.opencontainers.image.source="https://github.com/anthology-sources/anthology-source-streamrip"

# Same user ID as anthology-server, so both can write the shared imports volume.
RUN groupadd --gid 1000 anthology \
    && useradd --uid 1000 --gid anthology --home-dir /app --no-create-home anthology \
    && mkdir -p /data/imports /data/state \
    && chown -R anthology:anthology /data

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY LICENSE ./LICENSE

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1

# streamrip creates its configuration folder when it is imported and fails if it cannot. The folder
# has to exist, because the container may run with a read-only root file system.
RUN HOME=/app python -c "import streamrip"

USER anthology
EXPOSE 8420

ENTRYPOINT ["python", "-m", "anthology_source_streamrip"]
