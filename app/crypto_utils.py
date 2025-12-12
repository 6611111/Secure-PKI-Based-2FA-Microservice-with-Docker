from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend
import base64
import pyotp
import time
from pathlib import Path
import binascii
from typing import Union


def _ensure_path(p: Union[str, Path]) -> Path:
    return Path(p)


def load_private_key(path: Union[str, Path]):
    p = _ensure_path(path)
    data = p.read_bytes()
    return serialization.load_pem_private_key(data, password=None, backend=default_backend())


def load_public_key(path: Union[str, Path]):
    p = _ensure_path(path)
    data = p.read_bytes()
    return serialization.load_pem_public_key(data, backend=default_backend())


def decrypt_seed_b64(encrypted_b64: str, private_key) -> str:
    """
    Decrypt base64 ciphertext using RSA-OAEP with SHA-256 and MGF1(SHA-256).
    Returns UTF-8 string of hex seed (64 chars).
    Raises ValueError for invalid inputs/format.
    """
    try:
        ct = base64.b64decode(encrypted_b64)
    except Exception as e:
        raise ValueError("encrypted_seed is not valid base64") from e

    try:
        pt = private_key.decrypt(
            ct,
            padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
        )
    except Exception as e:
        # bubble up so caller can map to 400/500 appropriately
        raise

    try:
        seed_hex = pt.decode("utf-8").strip()
    except Exception as e:
        raise ValueError("Decrypted plaintext is not UTF-8") from e

    if len(seed_hex) != 64:
        raise ValueError("Decrypted seed length is not 64 characters")
    try:
        binascii.unhexlify(seed_hex)
    except Exception as e:
        raise ValueError("Decrypted seed is not valid hex") from e

    return seed_hex


def seed_hex_to_base32(seed_hex: str) -> str:
    """
    Convert 64-char hex -> raw bytes -> base32 string (RFC4648) without padding.
    """
    raw = binascii.unhexlify(seed_hex)
    b32 = base64.b32encode(raw).decode("utf-8")
    return b32.rstrip("=")


def totp_now(base32_seed: str, digits: int = 6, period: int = 30):
    """
    Return (code as string, valid_for_seconds int).
    Uses pyotp.TOTP (default SHA1).
    """
    totp = pyotp.TOTP(base32_seed, digits=digits, interval=period)
    now = int(time.time())
    valid_for = period - (now % period)
    return totp.now(), valid_for


def totp_verify(base32_seed: str, code: str, window: int = 1, digits: int = 6, period: int = 30) -> bool:
    totp = pyotp.TOTP(base32_seed, digits=digits, interval=period)
    # pyotp's valid_window uses +/- window steps
    return bool(totp.verify(code, valid_window=window))


def sign_with_rsa_pss(private_key, data: bytes) -> bytes:
    """
    Sign `data` with RSA-PSS + SHA-256, salt_length = MAX_LENGTH.
    Returns signature bytes.
    """
    sig = private_key.sign(
        data,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )
    return sig


def encrypt_with_rsa_oaep_b64(public_key, data: bytes) -> str:
    """
    Encrypt bytes `data` with RSA-OAEP(SHA-256) and return base64-encoded ciphertext string.
    """
    ct = public_key.encrypt(
        data,
        padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    return base64.b64encode(ct).decode("ascii")