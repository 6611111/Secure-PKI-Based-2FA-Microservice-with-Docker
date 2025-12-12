"""
Generate RSA-4096 keypair (PEM).
Writes:
- student_private.pem (unencrypted PEM, 0600)
- student_public.pem (PEM SubjectPublicKeyInfo, 0644)

Public exponent: 65537
Key size: 4096
"""
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from pathlib import Path

OUT_PRIV = Path("student_private.pem")
OUT_PUB = Path("student_public.pem")


def generate():
    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    # Write private key in PKCS8 (PEM)
    priv_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub = key.public_key()
    pub_pem = pub.public_bytes(encoding=serialization.Encoding.PEM, format=serialization.PublicFormat.SubjectPublicKeyInfo)

    OUT_PRIV.write_bytes(priv_pem)
    OUT_PUB.write_bytes(pub_pem)
    # set permissions
    try:
        OUT_PRIV.chmod(0o600)
        OUT_PUB.chmod(0o644)
    except Exception:
        pass
    print(f"Wrote {OUT_PRIV} and {OUT_PUB}")


if __name__ == "__main__":
    generate()