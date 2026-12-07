FROM nousresearch/hermes-agent:latest

USER root

RUN if ! command -v curl >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1; then \
      if command -v apt-get >/dev/null 2>&1; then \
        apt-get update && \
        apt-get install -y --no-install-recommends curl jq ca-certificates && \
        rm -rf /var/lib/apt/lists/*; \
      elif command -v apk >/dev/null 2>&1; then \
        apk add --no-cache curl jq ca-certificates; \
      fi; \
    fi

COPY entrypoint.sh /usr/local/bin/waqf-hermes-entrypoint.sh
RUN chmod +x /usr/local/bin/waqf-hermes-entrypoint.sh && \
    mkdir -p /opt/data /opt/waqf-profile

ENV HERMES_HOME=/opt/data \
    WAQF_PROFILE_DIR=/opt/waqf-profile \
    WAQF_HERMES_CMD="hermes gateway"

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD test -f "${HERMES_HOME}/config.yaml" && \
      if [ -n "${OPENAI_BASE_URL:-}" ]; then \
        curl -fsS --max-time 5 "${OPENAI_BASE_URL%/}/models" >/dev/null 2>&1 || \
        curl -fsS --max-time 5 "${OPENAI_BASE_URL%/v1}/api/tags" >/dev/null 2>&1 || \
        pgrep -f hermes >/dev/null 2>&1; \
      else \
        pgrep -f hermes >/dev/null 2>&1; \
      fi

ENTRYPOINT ["/usr/local/bin/waqf-hermes-entrypoint.sh"]
