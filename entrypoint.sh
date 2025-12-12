#!/usr/bin/env bash
set -euo pipefail

# Ensure mount dirs exist
mkdir -p /data /cron

# default API port if not provided
API_PORT="${API_PORT:-8080}"

# Ensure cron config is in place (copied by Dockerfile)
if [ -f /etc/cron.d/totp-cron ]; then
  chmod 0644 /etc/cron.d/totp-cron
fi

# Try starting cron daemon. On Debian-based images, "cron" binary is available.
# We start it in background so we can then start uvicorn in foreground.
if command -v service >/dev/null 2>&1; then
  service cron start || true
fi

# If cron is not started, try starting cron binary
if ! pgrep -x cron >/dev/null 2>&1; then
  # Start cron as background daemon
  cron || true
fi

# Start uvicorn in foreground
exec uvicorn app.main:app --host 0.0.0.0 --port "${API_PORT}"