#!/usr/bin/env python3
"""Inventory Star Trek decompressor streams and every ROM reference to them.

Static part: for each jsr/bsr/jmp to $C02A or $C3F4, walk back through the
straight-line code to find the instruction that loads a0, and resolve the
stream address when it is a constant or an indexed table of constants.
Dynamic part: merge stream addresses logged by emulator/probe/st_decompress_trace.lua.
Each stream is decompressed with the game's own routine under Unicorn.
"""

from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs
from unicorn import (
    UC_ARCH_M68K,
    UC_HOOK_CODE,
    UC_HOOK_MEM_READ,
    UC_MODE_BIG_ENDIAN,
    Uc,
)
from unicorn import m68k_const as m

ROOT = Path(__file__).resolve().parents[1]
ROM_PATH = ROOT / "firmware" / "star_trek_echoes.md"
TRACE_PATH = ROOT / "notes" / "st-decompress-trace.txt"
OUT_PATH = ROOT / "notes" / "st-asset-inventory.json"

C02A, C3F4 = 0x00C02A, 0x00C3F4
ROM_END = 0x200000
A0_REG = 8

MD = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)


def u16(rom, off):
    return struct.unpack_from(">H", rom, off)[0]


def u32(rom, off):
    return struct.unpack_from(">I", rom, off)[0]


def find_calls(rom):
    calls = []
    for off in range(0x200, ROM_END - 6, 2):
        op = u16(rom, off)
        target = None
        if op in (0x4EB9, 0x4EF9):
            target = u32(rom, off + 2)
        elif op in (0x6100, 0x4EBA):
            disp = struct.unpack_from(">h", rom, off + 2)[0]
            if disp == 0:
                continue
            target = off + 2 + disp
        elif op in (0x6000,):
            continue
        if target in (C02A, C3F4):
            calls.append((off, target))
    return calls


def decode_one(rom, off):
    ins = list(MD.disasm(rom[off : off + 12], off, count=1))
    return ins[0] if ins else None


def prev_insns(rom, off, limit=48):
    """Longest straight-line decode that ends exactly at off.

    Several earlier even addresses can decode through to the call, including
    false starts inside a previous instruction. The longest chain is the one
    that begins on a real boundary.
    """
    best = []
    floor = max(off - limit * 6, 0)
    for start in range(off - 2, floor, -2):
        pos = start
        chain = []
        ok = True
        while pos < off:
            ins = decode_one(rom, pos)
            if ins is None:
                ok = False
                break
            chain.append(ins)
            pos += ins.size
        if ok and pos == off and len(chain) > len(best):
            best = chain
    return best


def looks_like_c02a(rom, src):
    if src < 0x200 or src + 8 > ROM_END or src & 1:
        return False
    length = u32(rom, src)
    if length < 4 or length > 0x20000 or length & 3:
        return False
    cmd = rom[src + 4] >> 4
    return cmd <= 0x0B


def looks_like_c3f4(rom, src):
    if src < 0x200 or src + 4 > ROM_END or src & 1:
        return False
    word = u16(rom, src)
    count = word >> 1
    return 1 <= count <= 0x4000


def scan_pointer_table(rom, base, decoder):
    """Collect consecutive ROM pointers that look like streams for decoder."""
    found = []
    if base < 0x200 or base + 4 > ROM_END or base & 1:
        return found
    check = looks_like_c02a if decoder == C02A else looks_like_c3f4
    off = base
    misses = 0
    while off + 4 <= ROM_END and len(found) <= 512:
        ptr = u32(rom, off)
        off += 4
        if ptr == 0:
            # Empty slots appear at the front of some station tables.
            if found:
                misses += 1
                if misses > 2:
                    break
            continue
        if not check(rom, ptr):
            break
        found.append(ptr)
        misses = 0
    return found


BRANCH = re.compile(r"^(b..|db..|jmp|jsr|rts|rte|bra)$")


def writes_reg(ins, reg_name):
    if ins.mnemonic.startswith("movem"):
        return reg_name in ins.op_str.split(",")[-1] or "-" in ins.op_str.split(",")[-1]
    dest = ins.op_str.split(",")[-1].strip() if "," in ins.op_str else ""
    if dest == reg_name:
        return True
    if ins.mnemonic.split(".", 1)[0] in ("jsr", "bsr"):
        # Callees may clobber; the game's decompressors restore a0, but be conservative.
        return False
    return False


def resolve_a0(rom, call_off):
    """Return (kind, value, detail) for the a0 source at a call site."""
    chain = prev_insns(rom, call_off)
    if not chain:
        return ("undecoded", None, "")
    for idx in range(len(chain) - 1, -1, -1):
        ins = chain[idx]
        mn, ops = ins.mnemonic.split(".", 1)[0], ins.op_str
        if mn in ("lea", "movea", "move") and ops.endswith("a0"):
            src = ops.rsplit(",", 1)[0].strip()
            mm = re.fullmatch(r"\$([0-9a-f]+)\.l", src)
            if mm:
                return ("const", int(mm.group(1), 16), f"{ins.address:06X}")
            mm = re.fullmatch(r"\$([0-9a-f]+)\.w", src)
            if mm:
                v = int(mm.group(1), 16)
                return ("const", v - 0x1000000 if v & 0x800000 else v, f"{ins.address:06X}")
            # Indexed load. The table base is the previous lea/movea into a0.
            mm = re.fullmatch(r"\(a0,\s*d(\d)\.w\)", src)
            if mm:
                for prev in reversed(chain[:idx]):
                    if prev.mnemonic.split(".", 1)[0] in ("lea", "movea") and prev.op_str.endswith("a0"):
                        base_src = prev.op_str.rsplit(",", 1)[0].strip()
                        bm = re.fullmatch(r"\$([0-9a-f]+)\.l", base_src)
                        if bm:
                            return ("table", int(bm.group(1), 16), f"{ins.address:06X} {src}")
                        break
                return ("indirect", None, f"{ins.address:06X} {src}")
            mm = re.fullmatch(r"(-?\$[0-9a-f]+)?\(a(\d)\)", src)
            if mm:
                return ("indirect", None, f"{ins.address:06X} {src}")
            return ("computed", None, f"{ins.address:06X} {mn} {ops}")
        if writes_reg(ins, "a0"):
            return ("computed", None, f"{ins.address:06X} {mn} {ops} writes a0")
        if BRANCH.match(ins.mnemonic.split(".", 1)[0]) and ins.mnemonic.split(".", 1)[0] not in ("jsr", "bsr"):
            return ("branch", None, f"{ins.address:06X} {mn}")
    return ("unknown", None, "")


def decode_c02a(rom, src):
    """Python model of $C02A. Returns output bytes and compressed length."""
    if src + 4 > ROM_END:
        return {"error": "short header"}
    out_len = u32(rom, src)
    if out_len < 4 or out_len > 0x40000 or out_len & 3:
        return {"error": f"bad length {out_len}"}
    payload = src + 4
    pos = 0
    out = bytearray()
    prev = 0

    def take():
        nonlocal pos
        if payload + pos >= ROM_END:
            raise ValueError("truncated")
        b = rom[payload + pos]
        pos += 1
        return b

    def emit_long(value):
        nonlocal prev
        prev = value & 0xFFFFFFFF
        out.extend(prev.to_bytes(4, "big"))

    try:
        while len(out) < out_len:
            cmd = take()
            hi, lo = cmd >> 4, cmd & 0x0F
            if hi == 0:
                for _ in range(lo + 1):
                    emit_long(0)
            elif hi == 1:
                emit_long(int.from_bytes(bytes([lo]) * 4, "big") * 0x1111 & 0xFFFFFFFF)
                # mulu #$1111,d6 with d6=lo gives lo*0x1111 in the low word, then
                # swap and repeat, producing nibble pattern lo in every nibble.
                word = (lo * 0x1111) & 0xFFFF
                emit_long((word << 16) | word)
                # The first emit above is wrong; replace both with one correct long.
                del out[-8:]
                emit_long((word << 16) | word)
            elif hi == 2:
                dist = (lo + 2) * 4
                if dist > len(out):
                    return {"error": "short backref"}
                emit_long(int.from_bytes(out[-dist:], "big"))
            elif hi == 3:
                dist = ((lo << 8) | take())
                dist = (dist + 2) * 4
                if dist > len(out):
                    return {"error": "short backref"}
                emit_long(int.from_bytes(out[-dist:], "big"))
            elif hi == 4:
                for _ in range(lo + 1):
                    raw = bytes(take() for _ in range(4))
                    # Decoder assembles big-endian long from four bytes.
                    emit_long(int.from_bytes(raw, "big"))
            elif hi == 5:
                mask = take()
                value = prev
                bit = 0
                nibble = lo
                shift_mask = 0x0F
                work = mask
                # Replay the documented bit loop: while mask byte nonzero, test bits.
                b = mask
                i = 0
                nmask = 0x0F
                nval = lo
                while b:
                    if b & 1:
                        value = (value & ~nmask) | nval
                    b >>= 1
                    nmask = (nmask << 4) & 0xFFFFFFFF
                    nval = (nval << 4) & 0xFFFFFFFF
                    i += 1
                    if i > 8:
                        break
                emit_long(value)
            elif hi == 6:
                sel_a = take()
                choices = [lo, sel_a >> 4, sel_a & 0x0F]
                bits = take()
                value = prev
                nmask = 0x0F
                idx = 0
                b = bits
                while b:
                    if b & 1:
                        value = (value & ~nmask) | ((choices[idx] << (nmask.bit_length() - 4)) & nmask)
                        # choices are nibbles; place them at the current nibble.
                        shift = 0
                        m = nmask
                        while m and (m & 1) == 0:
                            m >>= 1
                            shift += 1
                        value = (value & ~nmask) | ((choices[idx] & 0x0F) << shift)
                        idx += 1
                    b >>= 1
                    nmask = (nmask << 4) & 0xFFFFFFFF
                    choices = [((c << 4) & 0xFFFFFFFF) for c in choices]
                emit_long(value)
            elif hi == 7:
                emit_long(((prev << 4) | lo) & 0xFFFFFFFF)
            elif hi == 8:
                emit_long(((prev >> 4) | (lo << 28)) & 0xFFFFFFFF)
            elif hi == 9:
                spec = take()
                a_count, b_count = spec >> 4, spec & 0x0F
                value = 0
                nval = lo
                for _ in range(a_count):
                    value |= nval
                    nval = (nval << 4) & 0xFFFFFFFF
                nval = 0  # remaining nibbles stay the fill? see decoder
                # Decoder: after a_count copies of nibble lo, fill the rest with
                # the high nibble of the second byte, shifted up.
                fill = (spec >> 4)  # overwritten below; recompute from spec correctly
                # Re-read the documented sequence from the disassembly.
                # d5 = lo, d4 = spec>>4, d3 = spec&0xF. Loop d3 times OR d5 and shift.
                # Then while d4: OR d4_nibble? The code shifts d4 left by 4 each time
                # after using the original d4 as a nibble value. Implement exactly.
                value = 0
                d5 = lo
                d4 = spec >> 4
                d3 = spec & 0x0F
                while d3:
                    value |= d5
                    d5 = (d5 << 4) & 0xFFFFFFFF
                    d4 = (d4 << 4) & 0xFFFFFFFF
                    d3 -= 1
                while d4:
                    value |= d4
                    d4 = (d4 << 4) & 0xFFFFFFFF
                emit_long(value)
            elif hi == 0x0A:
                b1 = take()
                b2 = take()
                d1 = lo
                d5 = b1 >> 4
                d4 = b1 & 0x0F
                d7 = b2 & 0x0F
                d3 = b2 >> 4
                value = 0
                while d3:
                    value |= d1
                    d1 = (d1 << 4) & 0xFFFFFFFF
                    d5 = (d5 << 4) & 0xFFFFFFFF
                    d4 = (d4 << 4) & 0xFFFFFFFF
                    d3 -= 1
                while d7:
                    value |= d5
                    d5 = (d5 << 4) & 0xFFFFFFFF
                    d4 = (d4 << 4) & 0xFFFFFFFF
                    d7 -= 1
                while d4:
                    value |= d4
                    d4 = (d4 << 4) & 0xFFFFFFFF
                emit_long(value)
            elif hi == 0x0B:
                b1 = take()
                b2 = take()
                sub = lo
                value = prev
                if sub == 0:
                    value = (value & 0x00FFFFFF) | (b1 << 24)
                elif sub == 1:
                    value = (value & 0xFF00FFFF) | (b1 << 16)
                elif sub == 2:
                    value = (value & 0xFFFF00FF) | (b1 << 8)
                elif sub == 3:
                    value = (value & 0xFFFFFF00) | b1
                elif sub == 4:
                    value = (value & 0x0000FFFF) | (b1 << 24) | (b2 << 16)
                elif sub == 5:
                    value = (value & 0x00FF00FF) | (b1 << 24) | (b2 << 8)
                elif sub == 6:
                    value = (value & 0x00FFFF00) | (b1 << 24) | b2
                elif sub == 7:
                    value = (value & 0xFF0000FF) | (b1 << 16) | (b2 << 8)
                elif sub == 8:
                    value = (value & 0xFF00FF00) | (b1 << 16) | b2
                elif sub == 9:
                    value = (value & 0xFFFF0000) | (b1 << 8) | b2
                else:
                    return {"error": f"bad sub {sub}"}
                # sub 4..9 consume the second byte; sub 0..3 peeked it but the
                # decoder increments a4 only for those cases. take() already
                # consumed b2, so rewind when the opcode did not.
                if sub <= 3:
                    pos -= 1
                emit_long(value)
            else:
                return {"error": f"bad command {hi:X}"}
            if len(out) > out_len:
                return {"error": "overrun"}
    except ValueError as exc:
        return {"error": str(exc)}
    if len(out) != out_len:
        return {"error": f"short output {len(out)} != {out_len}"}
    return {"header": 4, "out_len": out_len, "comp_len": 4 + pos, "data": bytes(out)}


def decode_c3f4(rom, src):
    if src + 2 > ROM_END:
        return {"error": "short header"}
    word = u16(rom, src)
    count = word >> 1
    if count < 1 or count > 0x4000:
        return {"error": f"bad count {count}"}
    pos = src + 2
    planes = [bytearray(), bytearray()]
    try:
        for plane in planes:
            left = count
            while left:
                if pos >= ROM_END:
                    raise ValueError("truncated")
                cmd = rom[pos]
                pos += 1
                if cmd & 0x80:
                    if cmd & 0x40:
                        n = (cmd & 0x3F) + 1
                        if pos + n > ROM_END:
                            raise ValueError("truncated literal")
                        plane.extend(rom[pos : pos + n])
                        pos += n
                        left -= n
                    else:
                        n = (cmd & 0x3F) + 2
                        if pos >= ROM_END:
                            raise ValueError("truncated rle")
                        plane.extend(bytes([rom[pos]]) * n)
                        pos += 1
                        left -= n
                else:
                    n = cmd + 2
                    plane.extend(b"\x00" * n)
                    left -= n
            if left < 0:
                return {"error": "plane overrun"}
    except ValueError as exc:
        return {"error": str(exc)}
    out = bytearray(count * 2)
    out[0::2] = planes[0]
    out[1::2] = planes[1]
    return {"header": 2, "out_len": count * 2, "comp_len": pos - src, "data": bytes(out), "length_word": word}


def decompress(rom, entry, src, max_out=0x40000):
    return unicorn_decompress(rom, entry, src, max_out)


def unicorn_decompress(rom, entry, src, max_out=0x40000):
    mu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    mu.ctl_set_cpu_model(m.UC_CPU_M68K_M68000)
    mu.mem_map(0, ROM_END)
    mu.mem_write(0, bytes(rom))
    mu.mem_map(0xFF0000, 0x10000)
    out_base = 0x01000000
    mu.mem_map(out_base, max_out)
    ret = 0xFF9000
    mu.mem_write(ret, b"\x4e\x75")
    mu.reg_write(m.UC_M68K_REG_SR, 0x2700)
    mu.reg_write(m.UC_M68K_REG_A7, 0xFF8000)
    mu.mem_write(0xFF8000, struct.pack(">I", ret))
    mu.reg_write(m.UC_M68K_REG_A0, src)
    mu.reg_write(m.UC_M68K_REG_A1, out_base)
    info = {"reads": []}

    def on_read(mu_, access, addr, size, value, user):
        info["reads"].append((addr, size))

    mu.hook_add(UC_HOOK_MEM_READ, on_read, begin=0, end=ROM_END)

    stop = 0x00C3EE if entry == C02A else 0x00C464

    def on_code(mu_, addr, size, user):
        if addr == stop:
            if entry == C02A:
                info["end"] = mu_.reg_read(m.UC_M68K_REG_A2) + mu_.reg_read(m.UC_M68K_REG_A4)
            else:
                info["end"] = mu_.reg_read(m.UC_M68K_REG_A0)
        if addr == ret:
            mu_.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code)
    try:
        mu.emu_start(entry, 0, timeout=30_000_000, count=200_000_000)
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "pc": mu.reg_read(m.UC_M68K_REG_PC)}
    if "end" not in info:
        return {"error": "no end"}
    if entry == C02A:
        header = 4
        out_len = u32(rom, src)
    else:
        header = 2
        out_len = (u16(rom, src) >> 1) * 2
    if out_len < 1 or out_len > max_out:
        return {"error": f"bad length {out_len}"}
    end = info["end"]
    # Reads of the header and payload bound the stream.
    payload_reads = [a + s for a, s in info["reads"] if src <= a < ROM_END and a >= src]
    read_end = max(payload_reads) if payload_reads else end
    data = bytes(mu.mem_read(out_base, out_len))
    return {
        "header": header,
        "out_len": out_len,
        "comp_len": max(end, read_end) - src,
        "data": data,
    }


def find_refs(rom, addr):
    needle = struct.pack(">I", addr)
    refs = []
    start = 0
    while True:
        i = rom.find(needle, start)
        if i < 0:
            break
        if i % 2 == 0:
            refs.append(i)
        start = i + 1
    return refs


def main():
    rom = ROM_PATH.read_bytes()
    patched = (ROOT / "port" / "star_trek_mpp.68k.bin").read_bytes()
    calls = find_calls(rom)
    streams = {}
    unresolved = []
    for off, target in calls:
        kind, value, detail = resolve_a0(rom, off)
        if kind == "const" and value is not None and 0x200 <= value < ROM_END:
            streams.setdefault((target, value), {"sites": []})["sites"].append(off)
        elif kind == "table" and value is not None:
            entries = scan_pointer_table(rom, value, target)
            if not entries:
                unresolved.append({"call": f"{off:06X}", "decoder": f"{target:04X}", "kind": kind, "detail": detail})
            for ptr in entries:
                streams.setdefault((target, ptr), {"sites": []})["sites"].append(off)
        else:
            unresolved.append({"call": f"{off:06X}", "decoder": f"{target:04X}", "kind": kind, "detail": detail})

    # Referenced addresses that decode as streams, including tables the
    # straight-line walk could not name.
    referenced = set()
    for off in range(0x200, ROM_END - 4, 2):
        ptr = u32(rom, off)
        if 0x200 <= ptr < ROM_END - 8:
            referenced.add(ptr)
    # Optional exhaustive pass. The call-site and table walk is the default;
    # --scan-refs also accepts any referenced address the decoder consumes.
    if "--scan-refs" in sys.argv:
      for ptr in sorted(referenced):
        for decoder, check in ((C02A, looks_like_c02a), (C3F4, looks_like_c3f4)):
            if (decoder, ptr) in streams or not check(rom, ptr):
                continue
            info = decompress(rom, decoder, ptr)
            if "error" in info:
                continue
            if ptr + info["comp_len"] > ROM_END or info["comp_len"] < info["header"] + 1:
                continue
            streams.setdefault((decoder, ptr), {"sites": []})

    traced = set()
    if TRACE_PATH.exists():
        for line in TRACE_PATH.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                traced.add((int(parts[0], 16), int(parts[1], 16)))
    for target, src in traced:
        streams.setdefault((target, src), {"sites": []})

    results = []
    for (target, src), meta in sorted(streams.items(), key=lambda kv: kv[0][1]):
        info = decompress(rom, target, src)
        entry = {
            "decoder": f"{target:04X}",
            "src": f"{src:06X}",
            "sites": [f"{s:06X}" for s in meta["sites"]],
            "traced": (target, src) in traced,
        }
        if "error" in info:
            entry["error"] = info["error"]
        else:
            entry.update(
                header=info["header"],
                out_len=info["out_len"],
                comp_len=info["comp_len"],
                refs=[f"{r:06X}" for r in find_refs(rom, src)],
            )
            # Stream must be untouched by the current port build.
            entry["unchanged_in_port"] = patched[src : src + info["comp_len"]] == rom[src : src + info["comp_len"]]
        results.append(entry)

    good = [r for r in results if "error" not in r]
    total = sum(r["comp_len"] for r in good)
    report = {
        "calls": len(calls),
        "streams": len(results),
        "decoded": len(good),
        "total_compressed": total,
        "unresolved_calls": unresolved,
        "entries": results,
    }
    OUT_PATH.write_text(json.dumps(report, indent=1))
    print(f"calls {len(calls)} streams {len(results)} decoded {len(good)} compressed bytes {total}")
    print(f"unresolved call sites {len(unresolved)}")
    for u in unresolved:
        print("  ", u)
    for r in results:
        if "error" in r:
            print("  error", r["decoder"], r["src"], r["error"])
        elif not r["unchanged_in_port"]:
            print("  changed by port", r["src"])
    # Overlap check
    spans = sorted((int(r["src"], 16), int(r["src"], 16) + r["comp_len"]) for r in good)
    for (a0, a1), (b0, b1) in zip(spans, spans[1:]):
        if b0 < a1:
            print(f"  overlap {a0:06X}-{a1:06X} {b0:06X}-{b1:06X}")


if __name__ == "__main__":
    sys.exit(main())
