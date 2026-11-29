"""Pure-Python RFC 8032 Ed25519 signing & verification (zero external deps, optional C backend)."""

from __future__ import annotations

import hashlib

Q = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, Q - 2, Q)) % Q
I_CONST = pow(2, (Q - 1) // 4, Q)


def _inv(x: int) -> int:
    return pow(x, Q - 2, Q)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(D * y * y + 1)
    x = pow(xx, (Q + 3) // 8, Q)
    if (x * x - xx) % Q != 0:
        x = (x * I_CONST) % Q
    if x % 2 != 0:
        x = Q - x
    return x


_BY = (4 * _inv(5)) % Q
_BX = _xrecover(_BY)
_B_EXT = (_BX, _BY, 1, (_BX * _BY) % Q)


def _ext_add(p: tuple[int, int, int, int], q: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q
    a = ((y1 - x1) * (y2 - x2)) % Q
    b = ((y1 + x1) * (y2 + x2)) % Q
    c = (t1 * 2 * D * t2) % Q
    d = (z1 * 2 * z2) % Q
    e = b - a
    f = d - c
    g = d + c
    h = b + a
    return (e * f) % Q, (g * h) % Q, (f * g) % Q, (e * h) % Q


def _scalarmult(p: tuple[int, int, int, int], e: int) -> tuple[int, int, int, int]:
    acc = (0, 1, 1, 0)
    addend = p
    while e > 0:
        if e & 1:
            acc = _ext_add(acc, addend)
        addend = _ext_add(addend, addend)
        e >>= 1
    return acc


def _encodepoint(p: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = p
    zi = _inv(z)
    xp = (x * zi) % Q
    yp = (y * zi) % Q
    bits = yp | ((xp & 1) << 255)
    return bits.to_bytes(32, "little")


def _decodepoint(s: bytes) -> tuple[int, int, int, int]:
    if len(s) != 32:
        raise ValueError("Invalid point length")
    unclamped = int.from_bytes(s, "little")
    y = unclamped & ((1 << 255) - 1)
    if y >= Q:
        raise ValueError("Point y out of field")
    x = _xrecover(y)
    if (x & 1) != (unclamped >> 255):
        x = Q - x
    if (-x * x + y * y - 1 - D * x * x * y * y) % Q != 0:
        raise ValueError("Point not on curve")
    return (x, y, 1, (x * y) % Q)


def _clamp_scalar(h_first32: bytes) -> int:
    a = bytearray(h_first32)
    a[0] &= 248
    a[31] &= 127
    a[31] |= 64
    return int.from_bytes(a, "little")


def derive_keypair(seed_32: bytes) -> tuple[bytes, bytes]:
    """Return (secret_seed_32, public_key_32) deterministically from a 32-byte seed."""
    if len(seed_32) != 32:
        seed_32 = hashlib.sha256(seed_32).digest()
    h = hashlib.sha512(seed_32).digest()
    a = _clamp_scalar(h[:32])
    pk = _encodepoint(_scalarmult(_B_EXT, a))
    return seed_32, pk


def sign(seed_32: bytes, public_key_32: bytes, message: bytes) -> bytes:
    h = hashlib.sha512(seed_32).digest()
    a = _clamp_scalar(h[:32])
    r = int.from_bytes(hashlib.sha512(h[32:] + message).digest(), "little") % L
    R = _encodepoint(_scalarmult(_B_EXT, r))
    k = int.from_bytes(hashlib.sha512(R + public_key_32 + message).digest(), "little") % L
    S = (r + k * a) % L
    return R + S.to_bytes(32, "little")


def verify(public_key_32: bytes, message: bytes, signature_64: bytes) -> bool:
    if len(public_key_32) != 32 or len(signature_64) != 64:
        return False
    try:
        R_bytes = signature_64[:32]
        S = int.from_bytes(signature_64[32:], "little")
        if S >= L:
            return False
        A = _decodepoint(public_key_32)
        R = _decodepoint(R_bytes)
        k = int.from_bytes(hashlib.sha512(R_bytes + public_key_32 + message).digest(), "little") % L
        lhs = _scalarmult(_B_EXT, S)
        rhs = _ext_add(R, _scalarmult(A, k))
        return _encodepoint(lhs) == _encodepoint(rhs)
    except Exception:
        return False
