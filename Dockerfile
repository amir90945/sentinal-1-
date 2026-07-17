FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Tehran

WORKDIR /app

# tzdata prevents ZoneInfo startup failures in slim images. gosu lets the
# container repair Railway volume ownership before dropping privileges.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        fonts-dejavu-core \
        gosu \
        tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system sentinel \
    && adduser --system --ingroup sentinel sentinel

COPY requirements.txt .
RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

COPY . .

# Restore any nested directories omitted by a GitHub web upload, then validate
# imports. The checksum-verified fallback archive is safe to keep in the repo.
RUN python /app/restore_runtime.py --target /app --bundle /app/sentinel_runtime.zip \
    && python -m compileall -q /app/main.py /app/bot.py /app/config.py /app/core /app/modules /app/services /app/repositories /app/handlers /app/jobs /app/ui \
    && python /app/main.py --check

RUN mkdir -p /app/data/backups /app/logs \
    && chmod +x /app/scripts/docker-entrypoint.sh \
    && ln -sf /app/scripts/docker-entrypoint.sh /usr/local/bin/sentinel-entrypoint \
    && chown -R sentinel:sentinel /app

ENTRYPOINT ["/usr/local/bin/sentinel-entrypoint"]

# The Docker start period provides startup grace. After that, health depends on
# a fresh application heartbeat and the recorded process being alive; merely
# having a ``main.py`` process is not sufficient when polling or jobs are stuck.
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=5 \
  CMD ["python", "scripts/healthcheck.py", "--max-age", "240"]

CMD ["python", "main.py"]
