# Minimal, clear Dockerfile. Installs cron and Python deps, copies app, starts cron and uvicorn.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=UTC \
    DATA_DIR=/data \
    CRON_DIR=/cron \
    API_PORT=8080 \
    STUDENT_PRIVKEY_PATH=/opt/app/student_private.pem \
    INSTRUCTOR_PUBKEY_PATH=/opt/app/instructor_public.pem

# Install cron and build deps
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    cron gcc libssl-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /opt/app

# Copy requirements & install first for caching
COPY requirements.txt /opt/app/requirements.txt
RUN pip install --no-cache-dir -r /opt/app/requirements.txt

# Copy application code
COPY app /opt/app/app
COPY tools /opt/app/tools
COPY cron /opt/app/cron
COPY entrypoint.sh /opt/app/entrypoint.sh

# Copy keys if present in repo root (your course required these be committed)
# If you do not commit keys, mount them at runtime or modify STUDENT_PRIVKEY_PATH env var.
COPY student_private.pem student_public.pem instructor_public.pem /opt/app/ || true

# Prepare directories and permissions
RUN mkdir -p /data /cron && chmod 700 /data && chmod 755 /cron

# Install cron file
RUN if [ -f /opt/app/cron/totp-cron ]; then cp /opt/app/cron/totp-cron /etc/cron.d/totp-cron && chmod 0644 /etc/cron.d/totp-cron; fi

# Make scripts executable
RUN chmod +x /opt/app/cron/generate_and_log_totp.py /opt/app/entrypoint.sh || true

EXPOSE 8080

VOLUME ["/data", "/cron"]

ENTRYPOINT ["/opt/app/entrypoint.sh"]