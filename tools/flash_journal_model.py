#!/usr/bin/env python3
"""Reference model for the two-bank Mission Log journal."""

import struct
import zlib

N, SIZE = 2901, 8192
BLANK = b"\xff" * SIZE


def be(n):
    return struct.pack(">I", n)


def crc(data):
    return zlib.crc32(data) & 0xFFFFFFFF


def record(seq, payload):
    assert len(payload) == N and 1 <= seq <= 0xFFFFFFFF
    prefix = b"ETNG" + struct.pack(">HHI", 1, N, seq)
    return prefix + be(crc(prefix + payload)) + payload + b"\xff" + b"\x00\x00"


def parse(s):
    if len(s) != SIZE or s[0xB66:0xB68] != b"\0\0":
        return None
    magic, version, length, seq, check = struct.unpack_from(">4sHHII", s)
    if (magic, version, length) != (b"ETNG", 1, N) or not seq:
        return None
    data = bytes(s[16 : 16 + N])
    if s[0xB65] != 255 or crc(s[:12] + data) != check:
        return None
    return seq, data


def latest(banks):
    rows = [(r[0], i, r[1]) for i, s in enumerate(banks) if (r := parse(s)) is not None]
    if len(rows) == 2 and rows[0][0] == rows[1][0]:
        raise ValueError("ambiguous generation")
    return max(rows, default=(0, None, None))


def plan(banks, data):
    seq, active, old = latest(banks)
    if data == old:
        return
    if seq == 0xFFFFFFFF:
        raise ValueError("generation exhausted")
    target = 0 if active is None else 1 - active
    rec = record(seq + 1, data)
    yield target, "erase", 0, None
    for pos in range(0, 0xB66, 2):
        word = rec[pos : pos + 2]
        if word != b"\xff\xff":
            yield target, "program", pos, word
    yield target, "verify", 0, rec[:0xB66]
    yield target, "commit", 0xB66, rec[0xB66:]


def apply(banks, op):
    idx, action, pos, value = op
    s = banks[idx]
    if action == "erase":
        s[:] = BLANK
    elif action == "verify":
        assert s[: pos + len(value)] == value and s[0xB66:0xB68] == b"\xff\xff"
    else:
        assert s[pos : pos + 2] == b"\xff\xff"
        s[pos : pos + 2] = value


if __name__ == "__main__":
    banks = [bytearray(BLANK), bytearray(BLANK)]
    count = 0
    for gen in range(1, 6):
        prev, owner, previous = latest(banks)
        new = bytes((gen + k) & 255 for k in range(N))
        for op in plan(banks, new):
            idx, action, offset, value = op
            assert idx != owner
            if action == "erase":
                for cut in (1, 12, 2918, SIZE // 2):
                    torn = [s.copy() for s in banks]
                    torn[idx][:cut] = BLANK[:cut]
                    assert latest(torn) == (prev, owner, previous)
            if action == "commit":
                banks[idx][offset : offset + 2] = b"\x00\xff"
                assert latest(banks) == (prev, owner, previous)
                banks[idx][offset : offset + 2] = b"\xff\xff"
            apply(banks, op)
            count += 1
            if action == "commit":
                assert latest(banks) == (gen, idx, new)
            else:
                assert latest(banks) == (prev, owner, previous)
        assert list(plan(banks, new)) == []
    banks[latest(banks)[1]][16] ^= 1
    assert latest(banks)[0] == 4
    print(count, "operation boundaries passed")
    print(record(1, bytes(N))[:16].hex())
