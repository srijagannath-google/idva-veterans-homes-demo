#!/usr/bin/env python3
"""Generate an RSA-2048 private key (PEM) and RFC 7517 Public JWK for VA Lighthouse CCG.

Usage:
    .venv/bin/python scripts/generate_va_ccg_jwk.py --out-dir ./secrets_local

Outputs:
    - va_ccg_private.pem   (chmod 600 — keep secret! Store in GCP Secret Manager `va-ccg-private-key`)
    - va_ccg_public.jwk.json (paste directly into VA's /sandbox-access CCG form)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def _int_to_base64url(val: int) -> str:
    length = (val.bit_length() + 7) // 8
    raw = val.to_bytes(length, byteorder="big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def generate_rsa_jwk_pair(kid: str | None = None) -> tuple[bytes, dict[str, str]]:
    """Generate a 2048-bit RSA private PEM and matching VA-compatible Public JWK dict."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_numbers = private_key.public_key().public_numbers()
    key_id = kid or f"va-ccg-{secrets.token_hex(6)}"
    jwk = {
        "kty": "RSA",
        "use": "sig",
        "alg": "RS256",
        "kid": key_id,
        "n": _int_to_base64url(pub_numbers.n),
        "e": _int_to_base64url(pub_numbers.e),
    }
    return pem_bytes, jwk


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate RSA-2048 PEM & Public JWK for VA CCG.")
    parser.add_argument(
        "--out-dir",
        default="./captures/va_ccg_keys",
        help="Directory to write va_ccg_private.pem and va_ccg_public.jwk.json (gitignored).",
    )
    parser.add_argument("--kid", default=None, help="Optional custom JWK Key ID (`kid`).")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    pem_bytes, jwk = generate_rsa_jwk_pair(kid=args.kid)

    pem_path = out_dir / "va_ccg_private.pem"
    jwk_path = out_dir / "va_ccg_public.jwk.json"

    pem_path.write_bytes(pem_bytes)
    os.chmod(pem_path, 0o600)
    jwk_path.write_text(json.dumps(jwk, indent=2) + "\n", encoding="utf-8")

    print("=" * 72)
    print("VA LIGHTHOUSE CLIENT CREDENTIALS GRANT (CCG) RSA-2048 KEYPAIR GENERATED")
    print("=" * 72)
    print(f"Private PEM (DO NOT COMMIT): {pem_path}")
    print(f"Public JWK file:             {jwk_path}")
    print(f"Key ID (VA_CCG_KEY_ID):      {jwk['kid']}")
    print("")
    print("Paste the JSON below into the 'OAuth Public Key (JWK)' field on:")
    print("  https://developer.va.gov/explore/api/veteran-service-history-and-eligibility/sandbox-access")
    print("-" * 72)
    print(json.dumps(jwk, indent=2))
    print("-" * 72)
    print("Upload private key to Secret Manager for Cloud Run:")
    print(f"  gcloud secrets create va-ccg-private-key --replication-policy=automatic || true")
    print(f"  gcloud secrets versions add va-ccg-private-key --data-file={pem_path}")


if __name__ == "__main__":
    main()
