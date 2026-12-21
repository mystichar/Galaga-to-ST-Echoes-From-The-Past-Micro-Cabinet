#!/usr/bin/env python3
"""Measure how much contiguous space LZSS recompression can free.

Uses the game decompressors under Unicorn, then a hash-chain LZSS packer.
Only streams that shrink are counted. Abutting streams are walked forward so
pointer-table loads that the static inventory missed are included.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = (ROOT / "firmware" / "star_trek_echoes.md").read_bytes()

spec = importlib.util.spec_from_file_location("inv", ROOT / "tools" / "st_asset_inventory.py")
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)


def lzss_long(data: bytes, window: int = 4096, max_match: int = 255) -> bytes:
    """LZSS with the pause token layout, plus a length extension.

    Length code 15 means the match is longer than 18. The next byte is
    match_length - 18. Offsets are 1..4096, stored minus one.
    """
    n = len(data)
    head = [-1] * 65536
    prev = [-1] * n
    out = bytearray()
    i = 0

    def insert(pos: int) -> None:
        if pos + 1 >= n:
            return
        key = (data[pos] << 8) | data[pos + 1]
        prev[pos] = head[key]
        head[key] = pos

    while i < n:
        flags_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len = 0
            best_off = 0
            max_len = min(max_match, n - i)
            if max_len >= 3 and i + 1 < n:
                key = (data[i] << 8) | data[i + 1]
                cand = head[key]
                walked = 0
                while cand >= 0 and i - cand <= window and walked < 256:
                    length = 0
                    span = i - cand
                    while length < max_len and data[cand + (length % span)] == data[i + length]:
                        length += 1
                    if length > best_len:
                        best_len = length
                        best_off = i - cand
                        if best_len == max_len:
                            break
                    cand = prev[cand]
                    walked += 1
            if best_len >= 3:
                off = best_off - 1
                if best_len <= 18:
                    out.append((off >> 4) & 0xFF)
                    out.append(((off & 0x0F) << 4) | (best_len - 3))
                else:
                    out.append((off >> 4) & 0xFF)
                    out.append(((off & 0x0F) << 4) | 0x0F)
                    out.append(best_len - 18)
                for k in range(best_len):
                    insert(i + k)
                i += best_len
            else:
                flags |= 1 << bit
                out.append(data[i])
                insert(i)
                i += 1
        out[flags_pos] = flags
    return bytes(out)


def packed_size(decoder: int, header: int, data: bytes) -> tuple[int, str]:
    linear = header + len(lzss_long(data))
    if decoder != inv.C3F4:
        return linear, "linear"
    planes = header + len(lzss_long(data[0::2])) + len(lzss_long(data[1::2]))
    if planes < linear:
        return planes, "planes"
    return linear, "linear"


def load_seeds() -> dict[tuple[int, int], None]:
    seeds: dict[tuple[int, int], None] = {}
    report = json.loads((ROOT / "notes" / "st-asset-inventory.json").read_text())
    for entry in report["entries"]:
        if "error" in entry:
            continue
        seeds[(int(entry["decoder"], 16), int(entry["src"], 16))] = None
    trace = ROOT / "notes" / "st-decompress-trace.txt"
    if trace.exists():
        for line in trace.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                seeds[(int(parts[0], 16), int(parts[1], 16))] = None
    return seeds


def main() -> None:
    streams: dict[tuple[int, int], dict] = {}
    pending = list(load_seeds())
    while pending:
        decoder, src = pending.pop()
        if (decoder, src) in streams or src in (0x1883F6, 0x1894B0):
            continue
        info = inv.unicorn_decompress(ROM, decoder, src)
        if (
            "error" in info
            or info["comp_len"] < 6
            or info["out_len"] < 16
            or info["out_len"] > 0x20000
            or src + info["comp_len"] > len(ROM)
        ):
            continue
        header = 4 if decoder == inv.C02A else 2
        new_len, kind = packed_size(decoder, header, info["data"])
        streams[(decoder, src)] = {
            "decoder": decoder,
            "src": src,
            "comp_len": info["comp_len"],
            "out_len": info["out_len"],
            "new_len": new_len,
            "kind": kind,
            "save": max(0, info["comp_len"] - new_len),
        }
        nxt = src + info["comp_len"]
        if nxt & 1:
            nxt += 1
        if nxt + 8 < len(ROM):
            pending.append((decoder, nxt))

    rows = sorted(streams.values(), key=lambda r: r["src"])
    print(f"streams {len(rows)} compressed {sum(r['comp_len'] for r in rows)} saved {sum(r['save'] for r in rows)}")
    clusters: list[list] = []
    for row in rows:
        end = row["src"] + row["comp_len"]
        if clusters and row["src"] <= clusters[-1][1] + 2:
            clusters[-1][1] = max(clusters[-1][1], end)
            clusters[-1][2] += row["save"]
            clusters[-1][3] += 1
        else:
            clusters.append([row["src"], end, row["save"], 1])
    clusters.sort(key=lambda c: -c[2])
    for start, end, save, count in clusters[:12]:
        print(f"{start:06X}-{end:06X} span {end - start} streams {count} saved {save}")
    out = ROOT / "notes" / "st-recompress-measure.json"
    out.write_text(json.dumps({"streams": rows, "clusters": [
        {"start": s, "end": e, "saved": v, "count": n} for s, e, v, n in clusters
    ]}, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
