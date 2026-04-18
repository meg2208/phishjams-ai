#!/usr/bin/env bash
# Runs DB migrations, then launches uvicorn. Railway injects $PORT.
set -euo pipefail

echo "[entrypoint] running alembic upgrade head"
alembic upgrade head

PORT="${PORT:-8000}"
echo "[entrypoint] starting uvicorn on 0.0.0.0:${PORT}"
exec uvicorn phishjams.api.app:app \
  --host 0.0.0.0 \
  --port "${PORT}" \
  --proxy-headers \
  --forwarded-allow-ips='*'
