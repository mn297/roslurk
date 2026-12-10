"""Hash bytes with XXH3-128, seed 0 and the default secret: the hash rmw_zenoh names each endpoint's gid by.

A Python port of the portable scalar path of XXH3-128 from xxHash (https://github.com/Cyan4973/xxHash, commit
`8ffd354cdfdf2d555f7cfc7eab023e9808801390`), the code rmw_zenoh copies into `simplified_xxhash3.cpp`. The original is
BSD-2-Clause, reproduced below; the port's changes are Apache-2.0, as the rest of roslurk.
"""

# xxHash - Extremely Fast Hash algorithm
# Header File
# Copyright (C) 2012-2023 Yann Collet
#
# BSD 2-Clause License (https://www.opensource.org/licenses/bsd-license.php)
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are
# met:
#
#    * Redistributions of source code must retain the above copyright
#      notice, this list of conditions and the following disclaimer.
#    * Redistributions in binary form must reproduce the above
#      copyright notice, this list of conditions and the following disclaimer
#      in the documentation and/or other materials provided with the
#      distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
# "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
# LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
# A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
# OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
# SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
# LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
# DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
# THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
# (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
# You can contact the author at:
#   - xxHash homepage: https://www.xxhash.com
#   - xxHash source repository: https://github.com/Cyan4973/xxHash

__all__ = ["xxh3_128"]

_M64 = (1 << 64) - 1
_P32_1, _P32_2, _P32_3 = 0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D
_P64_1, _P64_2, _P64_3, _P64_4, _P64_5 = (0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9,
                                          0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5)
_MX1, _MX2 = 0x165667919E3779F9, 0x9FB21C651E98DF25
_SECRET = bytes.fromhex(
    "b8fe6c3923a44bbe7c01812cf721ad1cded46de9839097db7240a4a4b7b3671f"
    "cb79e64eccc0e578825ad07dccff7221b8084674f743248ee03590e6813a264c"
    "3c2852bb91c300cb88d0658b1b532ea371644897a20df94e3819ef46a9deacd8"
    "a8fa763fe39c343ff9dcbbc7c70b4f1d8a51e04bcdb45931c89f7ec9d9787364"
    "eac5ac8334d3ebc3c581a0fffa1363eb170ddd51b7f0da49d316552629d4689e"
    "2b16be587d47a1fc8ff8b8d17ad031ce45cb3a8f95160428afd7fbcabb4b407e")


def _r64(b, i):
    return int.from_bytes(b[i:i + 8], "little")


def _r32(b, i):
    return int.from_bytes(b[i:i + 4], "little")


def _mul128(a, b):
    p = a * b
    return p & _M64, p >> 64


def _fold64(a, b):
    lo, hi = _mul128(a, b)
    return lo ^ hi


def _avalanche(h):
    h ^= h >> 37
    h = (h * _MX1) & _M64
    return h ^ (h >> 32)


def _avalanche64(h):
    h ^= h >> 33
    h = (h * _P64_2) & _M64
    h ^= h >> 29
    h = (h * _P64_3) & _M64
    return h ^ (h >> 32)


def _mix16(d, i, s):
    return _fold64(_r64(d, i) ^ _r64(_SECRET, s), _r64(d, i + 8) ^ _r64(_SECRET, s + 8))


def _mix32(lo, hi, d, i1, i2, s):
    lo = (lo + _mix16(d, i1, s)) & _M64
    lo ^= (_r64(d, i2) + _r64(d, i2 + 8)) & _M64
    hi = (hi + _mix16(d, i2, s + 16)) & _M64
    hi ^= (_r64(d, i1) + _r64(d, i1 + 8)) & _M64
    return lo, hi


def _xxh3_128(d: bytes) -> tuple[int, int]:
    """Give (low64, high64) of XXH3-128 of `d` with seed 0 and the default secret."""
    n = len(d)
    if n == 0:
        return (_avalanche64(_r64(_SECRET, 64) ^ _r64(_SECRET, 72)),
                _avalanche64(_r64(_SECRET, 80) ^ _r64(_SECRET, 88)))
    if n <= 3:
        cl = (d[0] << 16) | (d[n >> 1] << 24) | d[n - 1] | (n << 8)
        sw = int.from_bytes(cl.to_bytes(4, "little"), "big")
        ch = ((sw << 13) | (sw >> 19)) & 0xFFFFFFFF
        return (_avalanche64(cl ^ (_r32(_SECRET, 0) ^ _r32(_SECRET, 4))),
                _avalanche64(ch ^ (_r32(_SECRET, 8) ^ _r32(_SECRET, 12))))
    if n <= 8:
        keyed = (_r32(d, 0) + (_r32(d, n - 4) << 32)) ^ (_r64(_SECRET, 16) ^ _r64(_SECRET, 24))
        lo, hi = _mul128(keyed, (_P64_1 + (n << 2)) & _M64)
        hi = (hi + (lo << 1)) & _M64
        lo ^= hi >> 3
        lo ^= lo >> 35
        lo = (lo * _MX2) & _M64
        lo ^= lo >> 28
        return lo, _avalanche(hi)
    if n <= 16:
        ihi = _r64(d, n - 8)
        lo, hi = _mul128(_r64(d, 0) ^ ihi ^ (_r64(_SECRET, 32) ^ _r64(_SECRET, 40)), _P64_1)
        lo = (lo + ((n - 1) << 54)) & _M64
        ihi ^= _r64(_SECRET, 48) ^ _r64(_SECRET, 56)
        hi = (hi + ihi + (ihi & 0xFFFFFFFF) * (_P32_2 - 1)) & _M64
        lo ^= int.from_bytes(hi.to_bytes(8, "little"), "big")
        hlo, hhi = _mul128(lo, _P64_2)
        return _avalanche(hlo), _avalanche((hhi + hi * _P64_2) & _M64)
    if n <= 240:
        lo, hi = (n * _P64_1) & _M64, 0
        if n <= 128:
            for k in (3, 2, 1, 0):
                if n > 32 * k:
                    lo, hi = _mix32(lo, hi, d, 16 * k, n - 16 * (k + 1), 32 * k)
        else:
            for i in range(32, 160, 32):
                lo, hi = _mix32(lo, hi, d, i - 32, i - 16, i - 32)
            lo, hi = _avalanche(lo), _avalanche(hi)
            for i in range(160, n + 1, 32):
                lo, hi = _mix32(lo, hi, d, i - 32, i - 16, 3 + i - 160)
            lo, hi = _mix32(lo, hi, d, n - 16, n - 32, 103)
        return (_avalanche((lo + hi) & _M64),
                (-_avalanche((lo * _P64_1 + hi * _P64_4 + n * _P64_2) & _M64)) & _M64)
    acc = [_P32_3, _P64_1, _P64_2, _P64_3, _P64_4, _P32_2, _P64_5, _P32_1]

    def accumulate(off, s):
        for lane in range(8):
            v = _r64(d, off + 8 * lane)
            k = v ^ _r64(_SECRET, s + 8 * lane)
            acc[lane ^ 1] = (acc[lane ^ 1] + v) & _M64
            acc[lane] = ((k & 0xFFFFFFFF) * (k >> 32) + acc[lane]) & _M64

    stripes_per_block = (len(_SECRET) - 64) // 8
    block = 64 * stripes_per_block
    blocks = (n - 1) // block
    for b in range(blocks):
        for s in range(stripes_per_block):
            accumulate(b * block + 64 * s, 8 * s)
        for lane in range(8):
            a = acc[lane] ^ (acc[lane] >> 47) ^ _r64(_SECRET, len(_SECRET) - 64 + 8 * lane)
            acc[lane] = (a * _P32_1) & _M64
    for s in range(((n - 1) - block * blocks) // 64):
        accumulate(blocks * block + 64 * s, 8 * s)
    accumulate(n - 64, len(_SECRET) - 64 - 7)

    def merge(s, start):
        r = start
        for i in range(4):
            r = (r + _fold64(acc[2 * i] ^ _r64(_SECRET, s + 16 * i),
                             acc[2 * i + 1] ^ _r64(_SECRET, s + 16 * i + 8))) & _M64
        return _avalanche(r)

    return merge(11, (n * _P64_1) & _M64), merge(len(_SECRET) - 64 - 11, ~(n * _P64_2) & _M64)


def xxh3_128(data: bytes) -> bytes:
    """Give XXH3-128 of `data`, seed 0 and the default secret, as the low 64 bits then the high 64, each little-endian."""
    lo, hi = _xxh3_128(data)
    return lo.to_bytes(8, "little") + hi.to_bytes(8, "little")
