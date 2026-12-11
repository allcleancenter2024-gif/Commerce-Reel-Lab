FROM python:3.14-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7 AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy XDG_CACHE_HOME=/tmp/commerce-font-cache
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-cjk fontconfig \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.13.14
COPY pyproject.toml uv.lock ./
COPY packages/core ./packages/core
COPY services/api ./services/api
COPY services/worker ./services/worker
RUN uv sync --locked --no-dev --no-editable \
    && groupadd --gid 10001 commerce \
    && useradd --uid 10001 --gid 10001 --no-create-home commerce
ENV PATH="/app/.venv/bin:$PATH"
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "commerce_api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM runtime AS tests
USER root
RUN uv sync --locked --no-editable && mkdir /app/.local && chown 10001:10001 /app/.local
COPY tests ./tests
COPY scripts ./scripts
COPY packages/contracts/schemas ./packages/contracts/schemas
USER 10001:10001
CMD ["python", "scripts/run_tests.py", "-q", "--tb=short"]
