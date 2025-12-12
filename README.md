# Secure PKI-Based 2FA Microservice (FastAPI)

This project implements the assignment specification:
- RSA-4096 keypair (public exponent 65537, PEM)
- RSA-OAEP (SHA-256 + MGF1) decryption of instructor encrypted seed
- TOTP (SHA-1, 30s step, 6 digits). Seed conversion: 64-char hex -> bytes -> base32
- Endpoints:
  - POST /decrypt-seed { "encrypted_seed": "<BASE64>" } -> stores /data/seed.txt
  - GET /generate-2fa -> returns {"code":"123456","valid_for":N}
  - POST /verify-2fa { "code": "123456" } -> returns {"valid": true/false}
  - POST /sign-commit { "commit_hash": "<40-char hex>" } -> returns {"encrypted_signature": "<BASE64>"} (optional helper)
- Cron job runs every minute and appends "YYYY-MM-DD HH:MM:SS - 2FA Code: XXXXXX" to /cron/last_code.txt (UTC)
- Docker image exposes port 8080 and provides volumes /data and /cron

IMPORTANT: Your course requires committing student_private.pem, student_public.pem, and instructor_public.pem. Do not reuse these keys for any other purpose.

Quick local dev
1. Create virtualenv and install:
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt

2. Generate keys (if you do not already have them):
   python tools/generate_keys.py
   This writes `student_private.pem` (0600) and `student_public.pem` (0644).

3. Place `instructor_public.pem` in the project root (as provided by course resources).

4. Start app locally:
   uvicorn app.main:app --host 0.0.0.0 --port 8080

Docker build & run
1. Build:
   docker build -t totp-microservice:latest .

2. Run:
   docker run --rm -p 8080:8080 \
     -v $(pwd)/data:/data \
     -v $(pwd)/cron:/cron \
     totp-microservice:latest

Workflow summary
- Create your GitHub repo (use exact URL when requesting instructor seed).
- Request encrypted seed from instructor API using your public key -> save encrypted_seed (base64).
- POST the encrypted_seed to POST /decrypt-seed of your running container; it will decrypt and write /data/seed.txt.
- GET /generate-2fa and POST /verify-2fa for TOTP testing.
- Wait ~70+ seconds and verify /cron/last_code.txt has UTC timestamped code entries.

