FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HERMES_HOME=/home/hermes/.hermes \
    PORT=8100

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system hermes \
    && useradd --system --gid hermes --create-home --home-dir /home/hermes hermes \
    && mkdir -p /home/hermes/.hermes/config /app \
    && chown -R hermes:hermes /home/hermes /app

WORKDIR /app

COPY orchestrator/pyproject.toml /app/pyproject.toml
COPY orchestrator/src /app/src

RUN pip install --no-cache-dir PyYAML>=6.0 \
    && pip install --no-cache-dir --no-deps .

USER hermes

EXPOSE 8100

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8100/health || exit 1

ENTRYPOINT ["python", "-m", "waqf_orchestrator", "serve"]
