#!/usr/bin/env python3
"""Build the flash-save Star Trek image from an already patched pause image."""

from __future__ import annotations

import importlib.util
import json
import re
import struct
import subprocess
from pathlib import Path

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

ROOT = Path(__file__).resolve().parents[1]
PORT = Path(__file__).resolve().parent
VASM = ROOT / "tools" / "vasm" / "vasmm68k_mot.exe"
SRC_ROM = ROOT / "firmware" / "star_trek_echoes.md"

BANK1 = (0x103376, 0x123CAE)
BANK2 = (0x131CD6, 0x151571)
CODE_SRC = 0x4000
CODE_LEN = 0x4000
SAVE_A = 0x4000
SAVE_B = 0x6000
PLANE_SCRATCH = 0x00FFB000
PLANE_BACKUP = 0x00FFD000
PLANE_BACKUP_SAVE = 0x00FFF000
PLANE_BYTES = 0x2000
SHIM_GAME_JMP = None  # filled by scanning the patched image

MD = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)

spec = importlib.util.spec_from_file_location("inv", ROOT / "tools" / "st_asset_inventory.py")
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)


def lzss_compress(data: bytes, window: int = 4096, max_match: int = 255) -> bytes:
    """Optimal-parse LZSS. Lengths 3..17 use the short token; 18..255 use code 15."""
    n = len(data)
    best = [(0, 0)] * n
    for i in range(n):
        best_len = 0
        best_off = 0
        start = max(0, i - window)
        max_len = min(max_match, n - i)
        if max_len >= 3:
            for j in range(i - 1, start - 1, -1):
                length = 0
                span = i - j
                while length < max_len and data[j + (length % span)] == data[i + length]:
                    length += 1
                if length > best_len:
                    best_len = length
                    best_off = span
                    if best_len == max_len:
                        break
        best[i] = (best_len, best_off)

    cost = [0] * (n + 1)
    choice: list[tuple | None] = [None] * n
    for i in range(n - 1, -1, -1):
        best_cost = 1 + cost[i + 1]
        pick: tuple = ("lit",)
        best_len, best_off = best[i]
        for length in range(3, best_len + 1):
            token = 2 if length <= 17 else 3
            cand = token + cost[i + length]
            if cand < best_cost:
                best_cost = cand
                pick = ("match", length, best_off)
        cost[i] = best_cost
        choice[i] = pick

    out = bytearray()
    i = 0
    while i < n:
        flags_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if i >= n:
                break
            pick = choice[i]
            if pick[0] == "lit":
                flags |= 1 << bit
                out.append(data[i])
                i += 1
            else:
                length, off0 = pick[1], pick[2]
                off = off0 - 1
                if length <= 17:
                    out.append((off >> 4) & 0xFF)
                    out.append(((off & 0x0F) << 4) | (length - 3))
                else:
                    out.append((off >> 4) & 0xFF)
                    out.append(((off & 0x0F) << 4) | 0x0F)
                    out.append(length - 18)
                i += length
        out[flags_pos] = flags
    return bytes(out)


def lzss_decompress(src: bytes, out_len: int) -> bytes:
    out = bytearray()
    i = 0
    while len(out) < out_len:
        flags = src[i]
        i += 1
        for bit in range(8):
            if len(out) >= out_len:
                break
            if flags & (1 << bit):
                out.append(src[i])
                i += 1
            else:
                b1 = src[i]
                b2 = src[i + 1]
                i += 2
                off = ((b1 << 4) | (b2 >> 4)) + 1
                length = b2 & 0x0F
                if length == 15:
                    length = 18 + src[i]
                    i += 1
                else:
                    length += 3
                for _ in range(length):
                    out.append(out[-off])
    if len(out) != out_len:
        raise ValueError("lzss length mismatch")
    return bytes(out)


def assemble_with_header(source: Path, header: str, binary: Path, listing: Path) -> tuple[bytes, dict[str, int]]:
    wrapped = PORT / (source.stem + "_built.s")
    wrapped.write_text(header + source.read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run(
        [str(VASM), "-Fbin", "-o", str(binary), "-L", str(listing), str(wrapped)],
        check=True,
        cwd=str(PORT),
    )
    blob = binary.read_bytes()
    symbols: dict[str, int] = {}
    for line in listing.read_text(errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].startswith("A:"):
            symbols[parts[0]] = int(parts[1][2:], 16)
    return blob, symbols


def discover_streams(rom: bytes) -> list[dict]:
    seeds: set[tuple[int, int]] = set()
    report = json.loads((ROOT / "notes" / "st-asset-inventory.json").read_text())
    for entry in report["entries"]:
        if "error" in entry:
            continue
        seeds.add((int(entry["decoder"], 16), int(entry["src"], 16)))
    trace = ROOT / "notes" / "st-decompress-trace.txt"
    if trace.exists():
        for line in trace.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                seeds.add((int(parts[0], 16), int(parts[1], 16)))
    found: dict[tuple[int, int], dict] = {}
    pending = list(seeds)
    while pending:
        decoder, src = pending.pop()
        if (decoder, src) in found or src in (0x1883F6, 0x1894B0):
            continue
        if not (BANK1[0] <= src < BANK1[1] or BANK2[0] <= src < BANK2[1]):
            # Still decode seeds outside the banks so in-place recompression can see them.
            if (decoder, src) not in seeds:
                continue
        info = inv.unicorn_decompress(rom, decoder, src)
        if "error" in info or info["comp_len"] < 6 or info["out_len"] < 16:
            continue
        if src + info["comp_len"] > len(rom):
            continue
        found[(decoder, src)] = {
            "decoder": decoder,
            "src": src,
            "comp_len": info["comp_len"],
            "out_len": info["out_len"],
            "data": info["data"],
        }
        nxt = src + info["comp_len"]
        if nxt & 1:
            nxt += 1
        if BANK1[0] <= src < BANK1[1] or BANK2[0] <= src < BANK2[1]:
            pending.append((decoder, nxt))
    return sorted(found.values(), key=lambda row: row["src"])


def recompress_stream(stream: dict) -> bytes | None:
    data = stream["data"]
    decoder = stream["decoder"]
    header = 4 if decoder == inv.C02A else 2
    linear = lzss_compress(data)
    payload = linear
    planes = False
    if decoder == inv.C3F4 and __import__("os").environ.get("FLASH_PLANES", "1") != "0":
        even = lzss_compress(data[0::2])
        odd = lzss_compress(data[1::2])
        if len(even) + len(odd) < len(linear):
            payload = even + odd
            planes = True
    new_len = header + len(payload)
    if new_len >= stream["comp_len"]:
        return None
    if decoder == inv.C02A:
        head = struct.pack(">I", 0x80000000 | stream["out_len"])
    else:
        word = stream["out_len"]
        word |= 0x8000
        if planes:
            word |= 1
        head = struct.pack(">H", word)
    packed = head + payload
    # Round-trip check.
    if decoder == inv.C02A:
        got = lzss_decompress(packed[4:], stream["out_len"])
    elif planes:
        half = stream["out_len"] // 2
        # plane streams are concatenated; decode sequentially
        even = lzss_decompress(packed[2:], half)
        # find consumed length by recompressing is unnecessary; decode odd from the remainder
        # by walking the first stream.
        consumed = lzss_consumed(packed[2:], half)
        odd = lzss_decompress(packed[2 + consumed :], half)
        got = bytearray(stream["out_len"])
        got[0::2] = even
        got[1::2] = odd
        got = bytes(got)
    else:
        got = lzss_decompress(packed[2:], stream["out_len"])
    if got != data:
        raise SystemExit(f"round trip failed at {stream['src']:06X}")
    return packed


def lzss_consumed(src: bytes, out_len: int) -> int:
    out = 0
    i = 0
    while out < out_len:
        flags = src[i]
        i += 1
        for bit in range(8):
            if out >= out_len:
                break
            if flags & (1 << bit):
                i += 1
                out += 1
            else:
                length = src[i + 1] & 0x0F
                i += 2
                if length == 15:
                    length = 18 + src[i]
                    i += 1
                else:
                    length += 3
                out += length
    return i


def find_refs(rom: bytes, addr: int) -> list[int]:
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


def coalesce_bank(rom: bytearray, streams: list[dict], bank: tuple[int, int]) -> tuple[int, int]:
    rows = [s for s in streams if bank[0] <= s["src"] < bank[1]]
    rows.sort(key=lambda s: s["src"])
    if not rows or rows[0]["src"] != bank[0]:
        raise SystemExit(f"bank {bank[0]:06X} does not start on a stream")
    cursor = bank[0]
    mapping: dict[int, int] = {}
    packed_rows = []
    for stream in rows:
        if stream["src"] != cursor and stream["src"] != cursor + 1:
            raise SystemExit(f"gap before {stream['src']:06X}")
        packed = stream.get("packed")
        blob = packed if packed is not None else bytes(rom[stream["src"] : stream["src"] + stream["comp_len"]])
        packed_rows.append((stream, blob))
        cursor = stream["src"] + stream["comp_len"]
    write_at = bank[0]
    for stream, blob in packed_rows:
        # Word reads of the stream header require an even address.
        if write_at & 1:
            write_at += 1
        mapping[stream["src"]] = write_at
        write_at += len(blob)
    if write_at > bank[1]:
        raise SystemExit("coalesced bank overflow")
    # Apply moves from the end so overlapping copies stay intact. Rebuild instead.
    new_bank = bytearray(b"\xFF" * (bank[1] - bank[0]))
    for stream, blob in packed_rows:
        dest = mapping[stream["src"]] - bank[0]
        new_bank[dest : dest + len(blob)] = blob
    rom[bank[0] : bank[1]] = new_bank
    missing = []
    for old, new in mapping.items():
        if old == new:
            continue
        refs = find_refs(rom, old)
        # The packed image no longer contains the old stream bytes, but a ref
        # could have lived inside a stream. Search the pre-coalesce image? Refs
        # to stream starts live in code and pointer tables, which are outside
        # the packed payload. Search current ROM plus note misses.
        if not refs:
            missing.append(old)
            continue
        for ref in refs:
            rom[ref : ref + 4] = struct.pack(">I", new)
    if missing:
        print("chained streams without their own pointer: " + ", ".join(f"{a:06X}" for a in missing))
    free_start = write_at if (write_at & 1) == 0 else write_at + 1
    return free_start, bank[1] - free_start


def insn_at(rom: bytes, off: int):
    ins = list(MD.disasm(rom[off : off + 16], off, count=1))
    return ins[0] if ins else None


def relocate_code(rom: bytearray, dest: int, hole_end: int, early_stub: int) -> int:
    src = CODE_SRC
    size = CODE_LEN
    delta = dest - src
    if dest & 1:
        raise SystemExit("relocation destination is odd")
    original = bytes(rom)
    # Instruction starts inside the block.
    starts = set()
    pos = src
    while pos < src + size:
        ins = insn_at(original, pos)
        if ins is None:
            pos += 2
            continue
        starts.add(pos)
        pos += ins.size

    def map_addr(addr: int) -> int:
        if src <= addr < src + size:
            return addr + delta
        return addr

    # Copy first, then patch the moved image and the rest of ROM.
    rom[dest : dest + size] = original[src : src + size]
    rom[src : src + size] = b"\xFF" * size
    # The instruction at 0x7FFE continues six bytes into SA3. Keep that tail
    # with the relocated block so the following trampolines do not overwrite it.
    if original[0x7FFE:0x8006] != bytes.fromhex("33fc000000ff01be"):
        raise SystemExit("split boundary instruction changed")
    rom[dest + size : dest + size + 6] = original[0x8000:0x8006]

    abs_re = re.compile(r"\$([0-9a-f]+)\.(?:l|w)")
    pc_re = re.compile(r"\$([0-9a-f]+)\(pc")

    def patch_abs(pos: int, ins) -> None:
        # Only control transfers move with the block. LEA $7000 and similar
        # constants share this numeric range because they are VRAM addresses.
        if ins.mnemonic not in ("jsr", "jmp"):
            return
        for match in abs_re.finditer(ins.op_str):
            value = int(match.group(1), 16)
            if not (src <= value < src + size):
                continue
            raw = bytes(rom[pos : pos + ins.size])
            encoded = struct.pack(">I", value)
            at = raw.find(encoded)
            if at < 0:
                raise SystemExit(f"cannot find absolute operand at {pos:06X}")
            rom[pos + at : pos + at + 4] = struct.pack(">I", value + delta)

    tramp = dest + size + 6
    tramp_for: dict[tuple[int, str], int] = {}

    def emit_tramp(target: int, kind: str) -> int:
        nonlocal tramp
        key = (target, kind)
        if key in tramp_for:
            return tramp_for[key]
        if tramp & 1:
            tramp += 1
        if kind == "call":
            blob = b"\x4E\xB9" + struct.pack(">I", target) + b"\x4E\x75"
        else:
            blob = b"\x4E\xF9" + struct.pack(">I", target)
        if tramp + len(blob) > hole_end:
            raise SystemExit("trampoline island overflow")
        rom[tramp : tramp + len(blob)] = blob
        tramp_for[key] = tramp
        tramp += len(blob)
        return tramp_for[key]

    early = dest

    def emit_early(target: int) -> int:
        nonlocal early
        blob = b"\x4E\xF9" + struct.pack(">I", target)
        early -= len(blob)
        if early < early_stub:
            raise SystemExit("early stub window overflow")
        rom[early : early + len(blob)] = blob
        return early

    def patch_pc(pos: int, ins, new_target: int) -> None:
        if ins.size == 2:
            disp = new_target - (pos + 2)
            if -128 <= disp <= 127 and disp != 0:
                rom[pos + 1] = disp & 0xFF
                return
            # Keep the condition, but send the taken path through a nearby stub.
            stub = emit_early(new_target) if pos - early_stub < 0x1000 else emit_tramp(new_target, "jump")
            disp = stub - (pos + 2)
            if not -128 <= disp <= 127 or disp == 0:
                raise SystemExit(f"short branch stub out of range at {pos:06X}")
            rom[pos + 1] = disp & 0xFF
            return
        disp = new_target - (pos + 2)
        if -32768 <= disp <= 32767:
            rom[pos + ins.size - 2 : pos + ins.size] = struct.pack(">h", disp)
            return
        kind = "call" if ins.mnemonic.startswith("bsr") else "jump"
        stub = emit_tramp(new_target, kind)
        disp = stub - (pos + 2)
        if not -32768 <= disp <= 32767:
            raise SystemExit(f"trampoline out of range at {pos:06X}")
        rom[pos + ins.size - 2 : pos + ins.size] = struct.pack(">h", disp)

    # Moved block: absolute targets inside the block move with it. PC-relative
    # targets outside the block need a new displacement because the instruction moved.
    # Decode the original block so branch targets are the pre-move addresses.
    pos = src
    while pos < src + size:
        orig_ins = insn_at(original, pos)
        if orig_ins is None:
            pos += 2
            continue
        new_pos = dest + (pos - src)
        moved_ins = insn_at(bytes(rom), new_pos)
        if moved_ins is None:
            raise SystemExit(f"relocated decode failed at {new_pos:06X}")
        patch_abs(new_pos, moved_ins)
        branch = orig_ins.mnemonic.startswith(("b", "db")) and not orig_ins.mnemonic.startswith(
            ("bset", "bclr", "btst", "bchg")
        )
        target = None
        if branch:
            match = re.search(r"\$([0-9a-f]+)", orig_ins.op_str)
            if match:
                target = int(match.group(1), 16)
        else:
            pc = pc_re.search(orig_ins.op_str)
            if pc:
                target = int(pc.group(1), 16)
        if target is not None and not (src <= target < src + size):
            patch_pc(new_pos, moved_ins, target)
        pos += orig_ins.size

    # External absolute references: jsr/jmp/lea/pea and other long absolute forms.
    abs_ops = {0x4EB9, 0x4EF9}
    for off in range(0, len(rom) - 6, 2):
        if src <= off < src + size or dest <= off < dest + size:
            continue
        op = struct.unpack_from(">H", rom, off)[0]
        if op not in abs_ops:
            continue
        value = struct.unpack_from(">I", rom, off + 2)[0]
        if src <= value < src + size:
            rom[off + 2 : off + 6] = struct.pack(">I", value + delta)

    # The only real external PC-relative entry is the short branch at 0x3FFE.
    # Move the compare tail next to the relocated block and jump to it.
    if original[0x3FFE:0x4000] != bytes.fromhex("6D02"):
        raise SystemExit("boundary branch changed")
    if tramp & 1:
        tramp += 1
    tail = tramp
    relocated_4000 = dest
    relocated_4002 = dest + 2
    tail_code = bytearray()
    tail_code += original[0x3FF2:0x3FFE]
    # blt.w relocated_4002
    blt_at = tail + len(tail_code)
    tail_code += b"\x6D\x00" + struct.pack(">h", relocated_4002 - (blt_at + 2))
    tail_code += b"\x4E\xF9" + struct.pack(">I", relocated_4000)
    if tail + len(tail_code) > hole_end:
        raise SystemExit("boundary tail overflow")
    rom[tail : tail + len(tail_code)] = tail_code
    tramp = tail + len(tail_code)
    rom[0x3FF2:0x3FF8] = b"\x4E\xF9" + struct.pack(">I", tail)
    # 0x3FF8-0x3FFF is now unreachable dead code outside the save sectors.

    # Any other external PC-relative entry into the block is unexpected.
    # Only raw branch opcodes are considered, so data words are not decoded.
    for off in range(0, len(original) - 4, 2):
        if src <= off < src + size or 0x3FF2 <= off < 0x4000:
            continue
        op = struct.unpack_from(">H", original, off)[0]
        if (op & 0xF000) != 0x6000:
            continue
        disp8 = op & 0xFF
        if disp8 == 0:
            disp = struct.unpack_from(">h", original, off + 2)[0]
            target = off + 2 + disp
        elif disp8 == 0xFF:
            continue
        else:
            disp = disp8 - 256 if disp8 & 0x80 else disp8
            target = off + 2 + disp
        if target in starts and not (src <= off < src + size):
            print(f"ignored raw branch-like word {off:06X} -> {target:06X}")

    # Jump-table longs: rewrite only a run of two or more code pointers so a
    # lone VRAM constant such as $7000 is left alone.
    off = dest
    while off < dest + size - 3:
        value = struct.unpack_from(">I", rom, off)[0]
        if value in starts:
            run = off
            while run < dest + size - 3 and struct.unpack_from(">I", rom, run)[0] in starts:
                run += 4
            if run - off >= 8:
                for slot in range(off, run, 4):
                    old = struct.unpack_from(">I", rom, slot)[0]
                    rom[slot : slot + 4] = struct.pack(">I", old + delta)
            off = run
        else:
            off += 2

    # External jump tables loaded with lea and called through jsr/jmp (An).
    # Only pointers into the moved block change. A VRAM constant such as $7000
    # is relocated only when that address is also an instruction start in the block.
    lea_ops = {0x41F9, 0x43F9, 0x45F9, 0x47F9, 0x49F9, 0x4BF9, 0x4DF9, 0x4FF9}
    call_ops = set(range(0x4E90, 0x4E98)) | set(range(0x4ED0, 0x4ED8))
    patched_slots = set()
    for off in range(0, len(original) - 6, 2):
        if src <= off < src + size:
            continue
        op = struct.unpack_from(">H", original, off)[0]
        if op not in lea_ops:
            continue
        base = struct.unpack_from(">I", original, off + 2)[0]
        if not (0x200 <= base < len(original) - 4) or base & 1:
            continue
        window = original[off : off + 40]
        if not any(struct.unpack_from(">H", window, i)[0] in call_ops for i in range(0, len(window) - 1, 2)):
            continue
        slot = base
        while slot + 4 <= len(original):
            value = struct.unpack_from(">I", original, slot)[0]
            if value == 0 or value >= 0x200000 or value & 1:
                break
            if src <= value < src + size and value in starts and slot not in patched_slots:
                # Table may itself have moved if it lived in the relocated block.
                write_at = slot + delta if src <= slot < src + size else slot
                rom[write_at : write_at + 4] = struct.pack(">I", value + delta)
                patched_slots.add(slot)
            slot += 4
            if slot - base > 0x200:
                break
    if patched_slots:
        print(f"relocated jump-table slots {len(patched_slots)}")

    if rom[SAVE_A:SAVE_B + 0x2000] != b"\xFF" * 0x4000:
        # SAVE_B+0x2000 = 0x8000
        bad = next(i for i, b in enumerate(rom[0x4000:0x8000]) if b != 0xFF)
        raise SystemExit(f"save sectors not blank at {0x4000 + bad:06X}")
    return tramp


def sega_checksum(rom: bytes | bytearray) -> int:
    """16-bit sum of every word from $200 through the end of the image."""
    total = 0
    for offset in range(0x200, len(rom), 2):
        total = (total + int.from_bytes(rom[offset : offset + 2], "big")) & 0xFFFF
    return total


def build_flash_image(pause_rom: bytes) -> tuple[bytes, dict]:
    rom = bytearray(pause_rom)
    original = SRC_ROM.read_bytes()
    streams = discover_streams(original)
    saved = 0
    cache_path = ROOT / "notes" / "st-packed-streams.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    for stream in streams:
        key = f"{stream['decoder']:04X}:{stream['src']:06X}"
        if key in cache:
            packed = bytes.fromhex(cache[key]) if cache[key] else None
        else:
            packed = recompress_stream(stream)
            cache[key] = packed.hex() if packed else ""
        stream["packed"] = packed
        if packed is not None:
            saved += stream["comp_len"] - len(packed)
            # In-place write keeps the address until coalesce moves the bank streams.
            rom[stream["src"] : stream["src"] + len(packed)] = packed
    cache_path.write_text(json.dumps(cache))

    bank1_free = bank2_free = (0, 0)
    persistent = False
    code_dest = 0
    asset_base = 0
    flash_base = 0
    try:
        bank1_free = coalesce_bank(rom, streams, BANK1)
        bank2_free = coalesce_bank(rom, streams, BANK2)
    except SystemExit as exc:
        print(f"coalesce stopped: {exc}")
        bank1_free = (0, 0)
        bank2_free = (0, 0)

    need = CODE_LEN
    if bank1_free[1] >= need and bank2_free[1] >= 0x800 and __import__("os").environ.get("FLASH_NORELOC") != "1":
        code_dest = bank1_free[0] + 128
        if code_dest + CODE_LEN > bank1_free[0] + bank1_free[1]:
            raise SystemExit("not enough room for the relocated block and its stubs")
        relocate_code(rom, code_dest, bank1_free[0] + bank1_free[1], bank1_free[0])
        asset_base = bank2_free[0]
        persistent = True
    else:
        print(
            f"contiguous space bank1 {bank1_free[1]} bank2 {bank2_free[1]}; "
            "persistent backend disabled"
        )

    symbols = {}
    # Recompressed streams need the dispatcher even if the save backend stays off.
    if any(stream.get("packed") for stream in streams) and bank2_free[1] >= 0x400:
        if not persistent:
            asset_base = bank2_free[0]
        header = (
            f"ASSET_BASE\tequ\t${asset_base:06X}\n"
            f"PLANE_SCRATCH\tequ\t${PLANE_SCRATCH:06X}\n"
            f"PLANE_BACKUP\tequ\t${PLANE_BACKUP:06X}\n"
            f"PLANE_BACKUP_SAVE\tequ\t${PLANE_BACKUP_SAVE:06X}\n"
            f"PLANE_BYTES\tequ\t${PLANE_BYTES:04X}\n"
        )
        asset_blob, asset_syms = assemble_with_header(
            PORT / "asset_lz.s", header, PORT / "asset_lz.bin", PORT / "asset_lz.lst"
        )
        if len(asset_blob) > bank2_free[1]:
            raise SystemExit("dispatcher does not fit in the second bank hole")
        rom[asset_base : asset_base + len(asset_blob)] = asset_blob
        symbols = dict(asset_syms)

        # The stock decompressors sit above SA3, outside the relocated block.
        if rom[0xC02A:0xC030] != bytes.fromhex("48E7FFFE2448"):
            raise SystemExit("C02A prologue changed")
        if rom[0xC3F4:0xC3FA] != bytes.fromhex("48E73EE02449"):
            raise SystemExit("C3F4 prologue changed")
        rom[0xC02A:0xC030] = b"\x4E\xF9" + struct.pack(">I", symbols["c02a_dispatch"])
        rom[0xC3F4:0xC3FA] = b"\x4E\xF9" + struct.pack(">I", symbols["c3f4_dispatch"])

        if persistent:
            flash_base = asset_base + ((len(asset_blob) + 1) & ~1)
            flash_header = f"FLASH_BASE\tequ\t${flash_base:06X}\n"
            flash_blob, flash_syms = assemble_with_header(
                PORT / "flash_save.s", flash_header, PORT / "flash_save.bin", PORT / "flash_save.lst"
            )
            if flash_base + len(flash_blob) > bank2_free[0] + bank2_free[1]:
                raise SystemExit(
                    f"flash driver overflow: need {len(flash_blob)} have {bank2_free[0] + bank2_free[1] - flash_base}"
                )
            rom[flash_base : flash_base + len(flash_blob)] = flash_blob
            symbols.update(flash_syms)

            if rom[0x093026:0x09302C] != bytes.fromhex("4EB900010966"):
                raise SystemExit("load hook site changed")
            rom[0x093026:0x09302C] = b"\x4E\xB9" + struct.pack(">I", symbols["flash_load"])
            if rom[0x092E0C:0x092E12] != bytes.fromhex("4EB900010960"):
                raise SystemExit("store hook site changed")
            rom[0x092E0C:0x092E12] = b"\x4E\xB9" + struct.pack(">I", symbols["flash_store"])

            jmp = bytes.fromhex("4EF900002B66")
            at = rom.find(jmp)
            if at < 0:
                raise SystemExit("shim game jump not found")
            rom[at : at + 6] = b"\x4E\xF9" + struct.pack(">I", symbols["flash_boot"])

            if rom[0x2C60:0x2C66] != bytes.fromhex("4A7900C00004"):
                raise SystemExit("boot restore hook site changed")
            rom[0x2C60:0x2C66] = b"\x4E\xB9" + struct.pack(">I", symbols["flash_early"])

            if rom[0x4000:0x8000] != b"\xFF" * 0x4000:
                raise SystemExit("SA1/SA2 are not blank after relocation")

    checksum = sega_checksum(rom)
    rom[0x18E:0x190] = checksum.to_bytes(2, "big")
    if sega_checksum(rom) != checksum:
        raise SystemExit("header checksum did not stick")

    info = {
        "persistent": persistent,
        "saved": saved,
        "bank1_free": bank1_free,
        "bank2_free": bank2_free,
        "code_dest": code_dest,
        "asset_base": asset_base,
        "flash_base": flash_base,
        "symbols": {k: f"{v:06X}" for k, v in symbols.items()},
        "streams": len(streams),
        "header_checksum": f"{checksum:04X}",
    }
    (ROOT / "notes" / "st-flash-save-build.json").write_text(json.dumps(info, indent=1))
    return bytes(rom), info
