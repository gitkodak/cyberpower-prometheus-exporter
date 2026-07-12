# syntax=docker/dockerfile:1

FROM python:3.12-slim-bookworm AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

# Copy only the files required to build the Python wheel so dependency and
# package layers remain cacheable when documentation or tests change.
COPY pyproject.toml README.md ./
COPY cyberpower_prometheus_exporter/ ./cyberpower_prometheus_exporter/

RUN python -m pip wheel \
    --no-deps \
    --wheel-dir /wheels \
    .


FROM python:3.12-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="CyberPower Prometheus Exporter" \
      org.opencontainers.image.description="Prometheus exporter for CyberPower UPS devices using SNMP" \
      org.opencontainers.image.licenses="MIT"

ENV HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

# The Debian snmp package supplies the snmpget command used by the exporter.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends snmp \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /wheels/ /wheels/

RUN python -m pip install /wheels/*.whl \
    && rm -rf /wheels

WORKDIR /app

# Use a fixed, unprivileged numeric identity without adding account-management
# packages to the runtime image.
USER 65532:65532

EXPOSE 9120/tcp

# Docker normally sends SIGTERM. Python turns SIGINT into KeyboardInterrupt,
# allowing the exporter's existing clean-shutdown path to run on docker stop.
STOPSIGNAL SIGINT

# Check only that the HTTP listener accepts connections. Calling /metrics here
# would generate an unnecessary SNMP poll on every health-check interval.
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import os, socket; socket.create_connection(('127.0.0.1', int(os.environ.get('PORT', '9120'))), timeout=3).close()"]

CMD ["python", "-m", "cyberpower_prometheus_exporter"]
