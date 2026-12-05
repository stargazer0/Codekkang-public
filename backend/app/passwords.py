"""Password encoding shared by the demo seeder and login endpoint."""

import hashlib
import hmac
import secrets


_PREFIX = "scrypt$32768$8$3"
_MAX_LENGTH = 256


def _digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=32768, r=8, p=3, dklen=32, maxmem=64 << 20
    )


def hash_password(password: str) -> str:
    if not 1 <= len(password) <= _MAX_LENGTH:
        raise ValueError("Password must contain 1 to 256 characters.")
    salt = secrets.token_bytes(16)
    return f"{_PREFIX}${salt.hex()}${_digest(password, salt).hex()}"


def verify_password(password: str, encoded: str) -> bool:
    if not 1 <= len(password) <= _MAX_LENGTH or len(encoded) != len(_PREFIX) + 98:
        return False
    try:
        prefix, salt_hex, digest_hex = encoded.rsplit("$", 2)
        if prefix != _PREFIX or len(salt_hex) != 32 or len(digest_hex) != 64:
            return False
        salt = bytes.fromhex(salt_hex)
        digest = bytes.fromhex(digest_hex)
        if len(salt) != 16 or len(digest) != 32:
            return False
        return hmac.compare_digest(_digest(password, salt), digest)
    except ValueError:
        return False
