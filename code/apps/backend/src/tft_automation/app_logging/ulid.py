"""ULID event ids: 48-bit timestamp plus 80 bits of randomness."""

import secrets

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_ulid(now_ms: int) -> str:
    if now_ms < 0 or now_ms >= 2**48:
        raise ValueError("ULID timestamp is out of range")
    value = (now_ms << 80) | secrets.randbits(80)
    chars = ["0"] * 26
    for index in range(25, -1, -1):
        chars[index] = _ALPHABET[value & 31]
        value >>= 5
    return "".join(chars)
