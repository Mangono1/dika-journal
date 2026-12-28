
"""
DIKA JOURNAL PWA
Authentication Module

Autentikasi berbasis password dan signed token.
Menggunakan standard library Python tanpa dependensi tambahan.
"""

import os
import json
import time
import hmac
import hashlib
import secrets
import base64

from typing import Optional


# ============================================================
# CONFIGURATION
# ============================================================

JOURNAL_PASSWORD = os.getenv("JOURNAL_PASSWORD")

APP_SECRET_KEY = os.getenv("APP_SECRET_KEY")

TOKEN_EXPIRE_SECONDS = int(
    os.getenv("TOKEN_EXPIRE_SECONDS", "86400")
)


# ============================================================
# BASE64 UTILITIES
# ============================================================

def base64_encode(data: bytes) -> str:

    return base64.urlsafe_b64encode(
        data
    ).decode("utf-8").rstrip("=")


def base64_decode(data: str) -> bytes:

    padding = "=" * (-len(data) % 4)

    return base64.urlsafe_b64decode(
        data + padding
    )


# ============================================================
# CONFIGURATION VALIDATION
# ============================================================

def validate_auth_config():

    if not JOURNAL_PASSWORD:
        raise RuntimeError(
            "JOURNAL_PASSWORD belum dikonfigurasi."
        )

    if not APP_SECRET_KEY:
        raise RuntimeError(
            "APP_SECRET_KEY belum dikonfigurasi."
        )

    if len(APP_SECRET_KEY) < 32:
        raise RuntimeError(
            "APP_SECRET_KEY harus memiliki minimal 32 karakter."
        )

    if TOKEN_EXPIRE_SECONDS <= 0:
        raise RuntimeError(
            "TOKEN_EXPIRE_SECONDS harus lebih dari 0."
        )


# ============================================================
# PASSWORD VERIFICATION
# ============================================================

def verify_password(password: str) -> bool:
    """
    Memeriksa password menggunakan constant-time comparison.
    """

    if not JOURNAL_PASSWORD:
        return False

    if not isinstance(password, str):
        return False

    return hmac.compare_digest(
        password.encode("utf-8"),
        JOURNAL_PASSWORD.encode("utf-8")
    )


# ============================================================
# TOKEN SIGNATURE
# ============================================================

def create_signature(payload: str) -> str:

    if not APP_SECRET_KEY:
        raise RuntimeError(
            "APP_SECRET_KEY belum dikonfigurasi."
        )

    signature = hmac.new(
        APP_SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).digest()

    return base64_encode(signature)


# ============================================================
# CREATE ACCESS TOKEN
# ============================================================

def create_access_token() -> dict:
    """
    Membuat token autentikasi dengan masa berlaku.
    """

    validate_auth_config()

    now = int(time.time())

    payload_data = {
        "iat": now,
        "exp": now + TOKEN_EXPIRE_SECONDS,
        "jti": secrets.token_urlsafe(16)
    }

    payload_json = json.dumps(
        payload_data,
        separators=(",", ":")
    ).encode("utf-8")

    payload = base64_encode(payload_json)

    signature = create_signature(payload)

    token = payload + "." + signature

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_EXPIRE_SECONDS
    }


# ============================================================
# VERIFY ACCESS TOKEN
# ============================================================

def verify_access_token(
    token: Optional[str]
) -> Optional[dict]:
    """
    Memverifikasi tanda tangan dan masa berlaku token.

    Mengembalikan payload jika valid.
    Mengembalikan None jika tidak valid.
    """

    if not token or not APP_SECRET_KEY:
        return None

    try:

        parts = token.split(".")

        if len(parts) != 2:
            return None

        payload, supplied_signature = parts

        expected_signature = create_signature(
            payload
        )

        if not hmac.compare_digest(
            supplied_signature,
            expected_signature
        ):
            return None

        payload_data = json.loads(
            base64_decode(payload).decode("utf-8")
        )

        issued_at = int(payload_data["iat"])
        expires_at = int(payload_data["exp"])

        now = int(time.time())

        if expires_at <= now:
            return None

        if issued_at > now + 60:
            return None

        if expires_at <= issued_at:
            return None

        if not payload_data.get("jti"):
            return None

        return payload_data

    except (
        ValueError,
        TypeError,
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError
    ):
        return None


# ============================================================
# AUTHENTICATION STATUS
# ============================================================

def authentication_status(token: Optional[str]) -> dict:

    payload = verify_access_token(token)

    if payload is None:

        return {
            "authenticated": False,
            "expires_at": None
        }

    return {
        "authenticated": True,
        "expires_at": payload["exp"]
    }
