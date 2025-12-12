from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import os
from pathlib import Path
from .crypto_utils import (
    load_private_key,
    load_public_key,
    decrypt_seed_b64,
    seed_hex_to_base32,
    totp_now,
    totp_verify,
    sign_with_rsa_pss,
    encrypt_with_rsa_oaep_b64,
)
import uvicorn
import binascii

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
SEED_PATH = DATA_DIR / "seed.txt"
PRIVATE_KEY_PATH = Path(os.getenv("STUDENT_PRIVKEY_PATH", "/opt/app/student_private.pem"))
INSTRUCTOR_PUBKEY_PATH = Path(os.getenv("INSTRUCTOR_PUBKEY_PATH", "/opt/app/instructor_public.pem"))

app = FastAPI(title="Secure TOTP Microservice")


class DecryptSeedRequest(BaseModel):
    encrypted_seed: str


class VerifyRequest(BaseModel):
    code: str


class SignCommitRequest(BaseModel):
    commit_hash: str


@app.on_event("startup")
def startup():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # If seed exists, set restrictive perms
    try:
        if SEED_PATH.exists():
            SEED_PATH.chmod(0o600)
    except Exception:
        pass


@app.post("/decrypt-seed")
def decrypt_seed(req: DecryptSeedRequest):
    # Load private key
    try:
        priv = load_private_key(PRIVATE_KEY_PATH)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load private key: {e}")

    # Decrypt
    try:
        seed_hex = decrypt_seed_b64(req.encrypted_seed, priv)
    except ValueError as e:
        # bad input or invalid plaintext
        raise HTTPException(status_code=400, detail=f"Decryption failed: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Decryption error: {e}")

    # Validate seed
    if not isinstance(seed_hex, str) or len(seed_hex) != 64:
        raise HTTPException(status_code=500, detail="Decrypted seed is not 64-character hex")

    # Persist seed
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with SEED_PATH.open("w", newline="\n") as f:
            f.write(seed_hex)
        SEED_PATH.chmod(0o600)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write seed file: {e}")

    return {"status": "ok"}


@app.get("/generate-2fa")
def generate_2fa():
    if not SEED_PATH.exists():
        raise HTTPException(status_code=500, detail="Seed unavailable")
    try:
        seed_hex = SEED_PATH.read_text().strip()
        if len(seed_hex) != 64:
            raise HTTPException(status_code=500, detail="Seed file invalid")
        base32_seed = seed_hex_to_base32(seed_hex)
        code, valid_for = totp_now(base32_seed)
        return {"code": code, "valid_for": valid_for}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate TOTP: {e}")


@app.post("/verify-2fa")
def verify_2fa(req: VerifyRequest):
    if not SEED_PATH.exists():
        raise HTTPException(status_code=500, detail="Seed unavailable")
    if not req.code:
        raise HTTPException(status_code=400, detail="Missing code")
    try:
        seed_hex = SEED_PATH.read_text().strip()
        base32_seed = seed_hex_to_base32(seed_hex)
        valid = totp_verify(base32_seed, req.code, window=1)
        return {"valid": valid}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Verification failed: {e}")


@app.post("/sign-commit")
def sign_commit(req: SignCommitRequest):
    """
    Optional helper: sign a 40-char commit hash with student's private key (RSA-PSS SHA256, max salt),
    then encrypt the signature using the instructor public key (RSA-OAEP SHA256).
    Returns base64 encrypted signature which you can copy as "Encrypted Commit Signature".
    """
    # validate commit hash: 40 hex chars (git commit)
    commit_hash = req.commit_hash.strip().lower()
    if len(commit_hash) not in (40, 64):
        raise HTTPException(status_code=400, detail="commit_hash must be 40 (SHA1) or 64 (SHA256) hex chars")
    try:
        commit_bytes = binascii.unhexlify(commit_hash)
    except Exception:
        raise HTTPException(status_code=400, detail="commit_hash not valid hex")

    # load private key
    try:
        priv = load_private_key(PRIVATE_KEY_PATH)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load private key: {e}")

    # sign
    try:
        signature = sign_with_rsa_pss(priv, commit_bytes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Signing failed: {e}")

    # load instructor public key
    try:
        instr_pub = load_public_key(INSTRUCTOR_PUBKEY_PATH)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load instructor public key: {e}")

    # encrypt signature with instructor public key (OAEP SHA256)
    try:
        encrypted_b64 = encrypt_with_rsa_oaep_b64(instr_pub, signature)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Encryption of signature failed: {e}")

    return {"encrypted_signature": encrypted_b64}


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("API_PORT", "8080")), log_level="info")