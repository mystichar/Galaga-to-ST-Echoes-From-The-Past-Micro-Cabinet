# Persistent Mission Log saves on the Galaga Micro Player Pro

**Target**  My Arcade Galaga Micro Player Pro, RedKid 68000, U2 S29AL016D70TFI02, 2 MiB bottom-boot parallel NOR. Game payload 2,901 bytes (0x0B55). One externally programmed image, with the diagnostics and save driver built in.

**Design decision**  Keep the game's existing save buffer in RAM and mirror completed saves to alternating physical sectors. Boot loads the newest valid copy into the same RAM representation. The game never reads flash status as save data. There is no need for a second diagnostic ROM.

**Feasibility**  This is an implementation specification with an executable storage model. The model has been tested. The cabinet's write path, bus mapping, boot-code relocation, game hook locations and actual flash timing remain unverified. The supplied manual is documentation, not a linked game image. Do not use the example offsets as permission to erase occupied game data.

## 1. Establish the hardware contract before committing the image

1. With batteries and USB removed, verify the rail has discharged. On the empty U2 footprint, identify pin 1 from the package mark or board artwork. Confirm both VSS pads (27 and 46) against battery negative. Measure pad 11 (WE#) to 37 (VCC) and to VSS in both directions. Compare with the shorted-lead reading. A confirmed hard tie to VCC rules out software writes. A higher reading alone proves nothing about processor control. Do not drive against a tied rail.
2. Check pin 47 (BYTE#). This implementation requires high for x16. Establish flash data lane ordering and physical address translation using a known ROM word and the emulator's mapping. Do not infer hardware lane order from an XGPro file's byte order. CE# is 26, OE# is 28, RESET# is 12. If available, observe WE#, CE# and OE# during the integrated query using high-impedance probes.
3. Confirm that the processor's write cycles to the flash window are electrically valid. Check the RedKid mapper for overlapping registers and address mirrors. The known writes to address zero are loader latch operations. Never use address zero for flash commands, even for reset. A successful CPU store in an emulator only proves what its mapper implements.
4. Keep the verified original raw dump and chip ID. Build a separate candidate file. If the x16 mapping or destinations cannot be established, leave the persistent backend disabled and use the RAM implementation. A fallback can handle ignored writes. It cannot guarantee recovery from a bus lockup, a misdecoded mapper write or an invalid reset vector.

## 2. Reserve two physical erase units

All addresses below are **physical flash byte offsets**. End addresses in this table are inclusive.

| Sector | Range | Size | Proposed role |
|---|---|---:|---|
| SA0 | 0x000000..0x003FFF | 16 KiB | Keep reset vectors and initial boot path |
| SA1 | 0x004000..0x005FFF | 8 KiB | A, only after relocating all occupants |
| SA2 | 0x006000..0x007FFF | 8 KiB | B, only after relocating all occupants |
| SA3 | 0x008000..0x00FFFF | 32 KiB | Leave intact |
| SA4..SA34 | 0x010000..0x1FFFFF | 31 × 64 KiB | Alternative locations if already freed |

**Important for this board.** The earlier stock MAME trace showed a reset vector of 0x00006A28 after the bank switch. That CPU address falls inside the numerical SA2 range under an identity map. Trace the actual bank mapping before deciding what it references. Do not assume that moving the code at the initial reset PC is sufficient.

- Inventory every section, header, jump table, pointer, DMA source, compressed stream and bank alias that reaches the proposed sectors. Relink or relocate the occupants and repair references. Net storage reclaimed must cover both sectors plus the new driver and glue. Moving bytes alone cannot make space in a genuinely full image.
- Exclude the reserved regions from runtime image integrity checks or substitute 0xFF for them when computing the original checksum. Keep the external programmer's full-image verification. Test cold boot with arbitrary data in each save sector.
- Have the linker or packer reject any overlap with a game section. In the final raw 0x200000-byte image, require every byte of both reserved regions to be 0xFF. An erased pattern by itself does not prove a region is unused.
- If only one 64 KiB sector can be freed, use it plus any independently erasable freed sector large enough for the second record. If only one sector total is free, see §9. Never split one physical sector into two nominal erase units.

Generate a board-specific manifest at build time. Keep it outside the save sectors. The following example assumes the two small sectors have actually been liberated.

~~~text
A = { physical_start: 0x004000, length: 0x2000 }
B = { physical_start: 0x006000, length: 0x2000 }
FLASH_BYTES = 0x200000
PAYLOAD_BYTES = 0x0B55
EXPECTED_DEVICE = 0x2249
~~~

Include expected read-only sentinel words at several immutable addresses in the active mapping, including values distinguishable from CFI and autoselect responses. Copy expectations to RAM before changing modes. Pin the mapping for the entire transaction. If bank switching is needed, perform and undo it in RAM, with a separate verified translation for each mapping.

## 3. Integrate the game before writing a flash driver

| Required symbol | How to resolve in the working emulator |
|---|---|
| SAVE_VIEW | Trace the emulator's existing save backing store and export its 2,901 logical bytes. Check for odd/even byte lanes, stride, banks, metadata and multiple slots. |
| LOAD_HOOK | Break on the first read of that backing store after initialization. Restore it after the final RAM clear and before the game validates its save. |
| STORE_HOOK | Trace Computer → Mission Log → Record Mission Log. Break on the last checksum or validity write. Hook the successful completion path after it and before the success message. |
| RAM_DRIVER, STACK, STAGING | Reserve from the game's actual RAM map. Check high-water usage during battles, transitions, audio and saves. |
| FLASH_MAP | For each command, sentinel and sector offset, record the CPU address and the physical word the flash observes. |

Make two different saves and compare captures. Confirm the 2,901 bytes include the game's own checksum and any required slot table. If the emulator file has a wrapper, serialize the logical game data, not the wrapper. Keep payload ordering opaque. Do not byte-swap it a second time.

1. Implement read and write access to the logical save buffer in RAM. If the port uses original cartridge SRAM addresses, redirect all relevant reads, writes and enable-register handling to the shadow implementation. Do not assume that writes just beyond the 2 MiB ROM create memory on RedKid.
2. On boot, initialize the game’s normal empty-save representation. If the storage scan succeeds, scatter the payload back into the shadow using the same mapping used to gather it. Never copy 2,901 bytes contiguously into a strided buffer.
3. On save completion, freeze changes and gather a stable snapshot. Compare against the latest validated record. Skip identical data. Flush once per completed game save, never once per intercepted byte. Pass the game’s own validation before committing.
4. Preserve the overwritten instructions in a trampoline, register and condition-code expectations, stack alignment and return address. Use a JMP back after replaying displaced instructions when the hook replaces a basic block. Relocate PC-relative operands. Do not assume a particular register holds success.
5. On failure keep the RAM save available and report “Session only”. Never label a failed write as persistent. Preserve a dirty flag for explicit retry. If HOME performs a full reset, session saves may also disappear.

## 4. RAM execution boundary

Use a dedicated linker section with a flash load address and RAM run address. Link for the **run** address, copy the section before first use and compare the copy while the array is readable. Include every called helper, lookup table, literal, timeout path, mapper routine and error loop. Reserve 0x0B68 bytes for a complete staged record plus the shadow if separate, driver, context and measured stack. CRC can run outside the busy interval.

Before entering a transaction, display the saving message, finish outstanding video DMA, prevent new flash DMA, and quiesce any sound CPU or other bus master that can fetch ROM. Preserve the old hardware state. Run in supervisor mode. Mask interrupts before changing the mapper or flash mode. A 68000 interrupt mask does not prevent bus errors, address errors or level-7 events. Keep the RAM code free of exceptions and account for any watchdog that normally runs from an interrupt. Do not use a VBlank counter as the deadline while interrupts are masked.

~~~asm
; Motorola syntax, schematic wrapper. Enter with a verified RAM stack.
; Caller has already quiesced other masters. Return result via RAM context.
        move.w  sr,-(sp)
        ori.w   #$0700,sr
        movem.l d0-d7/a0-a6,-(sp)
        jsr     ram_transaction.l
; Return here only with original mapper and verified normal array reads.
        movem.l (sp)+,d0-d7/a0-a6
        move.w  (sp)+,sr
        rts
~~~

Disassemble the final linked RAM section. Reject calls into ROM, compiler division or copy helpers outside RAM, ROM jump tables and embedded pointers to flash constants. Use explicit aligned MOVE.W bus operations. For C, use volatile 16-bit accessors with compiler barriers and inspect generated instructions. Avoid CLR, bit operations and other read-modify-write instructions on flash. Do not use a C null pointer to access CPU address zero. Implement any required read there with an assembly accessor.

## 5. Integrated, nondestructive qualification

In the following pseudocode, R and W take **byte offsets**, translated by FLASH_MAP, and transfer one x16 word. The listed values assume flash DQ0..15 map directly to CPU data bits. In a linear mapping the chip's word address 0x555 is CPU byte offset 0xAAA. Do not double the byte offsets again. Confirm the low command byte actually drives DQ0..7.

~~~text
U1 = 0x0AAA
U2_CMD = 0x0554
RESET_ADDR = 0x00AA

unlock():
    W(U1,     0x00AA)
    W(U2_CMD, 0x0055)

query():
    assert immutable array sentinels match
    before = [R(0x20), R(0x22), R(0x24), R(0x4E)]
    W(0x00AA, 0x0098)
    answer = [R(0x20), R(0x22), R(0x24), R(0x4E)]
    W(RESET_ADDR, 0x00F0)
    require normal array sentinels and original before values restored
    if answer == before or answer != [0x51, 0x52, 0x59, 0x15]:
        return SESSION_ONLY

    unlock()
    W(U1, 0x0090)
    maker = R(0x0000) & 0xFF       # read only, if mapped to the flash
    device = R(0x0002)
    protA = R(A.start + 4) & 0xFF
    protB = R(B.start + 4) & 0xFF
    W(RESET_ADDR, 0x00F0)
    require normal array sentinels restored
    if (maker, device, protA, protB) != (1, 0x2249, 0, 0):
        return SESSION_ONLY
    return COMMAND_PATH_OK
~~~

Use a documented flash alias for manufacturer ID if reads at zero are intercepted, otherwise fail closed. In CFI mode high word-address bits A7 and up must be zero. The 0x15 size exponent means 2²¹ bytes. Protection data is 0 for unprotected, 1 for protected. Reset out of each mode separately even on mismatch. Do not enter CFI from autoselect. Never attempt to change sector protection or apply a programming voltage on this board.

If array restoration fails, stay in RAM. Do not return through flash just to display an error. If array reads work but qualification fails, allow validated read-only recovery where mapping is known and disable all program and erase commands.

Run this probe automatically from the final image after early hardware initialization and before loading saves. Offer a diagnostic display by holding 1P + 2P + Fire at boot. Report raw QRY, ID, protection bytes, active bank, sequence and last result. A passed query proves command reception only. The first intentional save and a subsequent cold boot establish actual persistence. Do not erase a sector merely to conduct the boot test.

## 6. On-flash format version 1

Store one record at the beginning of each sector. All integer fields are big-endian in the CPU-visible byte stream. All field endpoints below are inclusive.

| Offset | Bytes | Field |
|---|---:|---|
| 0x000..0x003 | 4 | ASCII ETNG |
| 0x004..0x005 | 2 | Version 0x0001 |
| 0x006..0x007 | 2 | Length 0x0B55 |
| 0x008..0x00B | 4 | Generation, starting at 1 |
| 0x00C..0x00F | 4 | CRC-32/ISO-HDLC of bytes 0..11 followed by payload only |
| 0x010..0xB64 | 2,901 | Original save bytes |
| 0xB65 | 1 | Erased padding 0xFF |
| 0xB66..0xB67 | 2 | Commit word, 0xFFFF until verified, then 0x0000 |
| 0xB68..sector end | Remaining | Leave erased |

Compute the CRC with initial state 0xFFFFFFFF, reflected polynomial 0xEDB88320 and final XOR 0xFFFFFFFF. The CRC of ASCII 123456789 is 0xCBF43926. A generation-1 all-zero payload gives header hex 45544e4700010b5500000001079b2025. For the last odd payload byte, program (last_byte << 8) | 0xFF at offset 0xB64. Never read an odd-aligned 68000 word.

### Boot and transaction rules

1. Independently validate both banks. Require an exactly zero commit word, magic, version, fixed length, nonzero generation, erased pad and valid CRC. Check fixed bounds before reading any length from untrusted storage. Apply the game's own validation if available. Select the greatest valid generation. Equal valid generations are ambiguous, so inhibit writes. Stop at 0xFFFFFFFF rather than wrapping.
2. With no valid record, start with the normal empty save. Before allowing a first save on unexpected nonblank data, ask the player to explicitly initialize storage from diagnostics. Preserve unknown newer format versions. Do not erase on boot.
3. For the first save target A. Otherwise target the bank opposite the newest valid record. Validate the destination against the two compiled descriptors and the current mapping. Reject the active bank, unknown addresses, wrong sizes or protected sectors.
4. Erase only the destination, then blank-check every word of that sector. Always re-erase even if it reads blank after an interrupted operation. Keep the active record untouched.
5. Program the header and payload in ascending word order. Skip 0xFFFF. Read back each word, then compare the entire staged prefix through 0xB65 and confirm the commit word is still erased. Recompute the CRC from flash while it is in array mode.
6. Program exactly one final 0x0000 at 0xB66. Read back and validate the complete record. Mark success only when it matches the intended sequence and payload. Do not invalidate or erase the old bank. On a reported failure, rescan before retrying because the commit may have actually completed.

An interrupted first save may leave no valid record. Later interruptions should leave the prior bank intact assuming the flash obeys its electrical limits and writes stay confined to the target. A power interruption during programming can leave marginal cells. CRC and two banks reduce risk but cannot guarantee retention under out-of-spec brownouts.

## 7. Flash operations and failure handling

Use only these primitives behind the destination checks. The unlock cycles below are ordinary program-command prefixes and do not disable sector protection. In particular, never implement chip erase in the cabinet driver.

~~~text
program_word(bank, off, data):
    require qualified, bank == authorized_inactive_bank
    require even off, 0 <= off <= 0xB66
    require off < 0xB66 or (prefix_verified and data == 0)
    p = bank.start + off
    require R(p) == 0xFFFF
    if data == 0xFFFF: return OK
    unlock()
    W(U1, 0x00A0)
    W(p, data)
    wait_ready(p, PROGRAM)
    require R(p) == data

erase_bank(bank):
    require qualified, bank == authorized_inactive_bank
    require bank is exactly one of the two compiled physical sectors
    unlock()
    W(U1, 0x0080)
    unlock()
    W(bank.start, 0x0030)
    wait_ready(bank.start, ERASE)
    require R(bank.start + off) == 0xFFFF for every even off in [0, bank.length)

wait_ready(p, kind):
    start independent deadline
    loop:
        a = R(p)
        b = R(p)
        if ((a XOR b) AND 0x0040) == 0: break
        if (b AND 0x0020) != 0:
            c = R(p)
            d = R(p)
            if ((c XOR d) AND 0x0040) == 0: break
            W(RESET_ADDR, 0x00F0)      # confirmed DQ5 failure
            require array restoration before returning to caller
            abort transaction with FLASH_FAILURE
        if deadline expired:
            latch TIMEOUT in RAM
            remain in RAM until a safe terminal state is established
    require immutable sentinels restored
    if TIMEOUT was latched: abort transaction
    return OK
~~~

Each R must be a distinct physical bus read. Use DQ6 toggle and DQ5 recheck per the datasheet. This driver never suspends erase. Stable status alone is insufficient because an ignored command can also read stable. Check the target data. Stop on the first error. Never progress to the commit after a failed program.

The CFI timing fields for this part imply a 512 µs maximum word-program timeout (2⁴ × 2⁵ µs) and a 16,384 ms maximum block-erase timeout (2¹⁰ × 2⁴ ms). Use conservative supervisory deadlines such as 2 ms per word and 20 s per sector, measured by a free-running clock that continues with interrupts masked. If no such counter is available, calibrate a RAM-only bounded loop against the fastest supported CPU clock and minimum bus-cycle timing. Do not treat nominal timing as completion.

After a software timeout continue polling from RAM with writes inhibited. If DQ5 confirms failure, follow its reset path. If toggling never stops, stay in a RAM-only fault path with a display indication if possible. A software reset command cannot terminate an active sector erase. Never jump back into an unverified array. Re-enable the original mapper and other bus masters only after array recovery. A real hardware reset mid-erase leaves that destination suspect.

## 8. One external programming pass

### Before soldering

- Run the model below and integrate the same test vectors with the emulator's 68000 implementation. Log CPU address, decoded physical byte offset, bus width, data, mapper state and command state. Make the simulated flash reject ordinary writes to the ROM array.
- Model read-array, query, autoselect, unlock, program, sector erase and busy states. During busy, fail the test on any instruction fetch, DMA or unapproved read from flash. A PC trace confined to RAM is necessary but cannot detect other bus masters alone.
- Inject ignored writes, swapped lanes, wrong ID, protected A or B, DQ5 failure, permanent busy, corrupt CRC, partial erase and reset before and after commit. Check the original array outside A and B byte for byte after every run. Verify both a real game save and a later cold restore with RAM cleared. Test starting a new mission and overwriting an older save.
- Check the candidate's final flash order and size against the known good dump. Preserve a stock backup. With XGPro's S29AL016D70TFI02 profile and ADP_F48-EX-1, use Pin Detect and Check ID. Resolve every contact fault. Perform one external erase/program/verify session, then read back and compare all 2,097,152 bytes with the candidate before reinstalling U2.

### After installation

1. Start on a stable supply. Inspect the integrated diagnostics. Expect QRY, size 0x15, ID 0x2249 and both protection results 0x00. Do not force persistence on failed checks.
2. Record a distinct mission through the normal game menu. Expect A, generation 1 and verified CRC. Wait until the saving indicator clears.
3. Remove all power, restore it, and use Review Mission Log. Verify the actual location, inventory and progress. Change the game state and repeat. Expect B, generation 2. A third save should reuse A with generation 3.
4. If available, scope WE# with CE# during qualification. No WE# pulses explain a missing command path. Pulses by themselves do not establish correct chip select, bus lane, protection or write timing. Avoid intentional brownout testing on the only assembled unit.

## 9. If exactly one 64 KiB sector is available

Use an append-only log of 21 slots with stride 0xC00, leaving 0x400 bytes unused. Place the same 0xB68-byte record at each slot start. Scan every slot independently and select the highest valid generation. Skip damaged slots and append only to an untouched erased slot after the last occupied slot. Never overwrite a partially written slot. Do not use the two-bank erase routine for this variant. The host model below covers the two-bank layout only.

When the sector fills, stop persistent saves and retain RAM saves until explicit maintenance or a second erase unit is available. Automatic reclamation would erase the only valid save before its replacement exists. Two 8 KiB sectors are preferable when both can be freed. A large sector paired with a small one can also use the main algorithm with sector-specific erase lengths.

## 10. Executable reference and regression check

Copy this block to journal.py and run with Python 3.9 or later, with assertions enabled. It models record selection and write ordering in CPU-visible bytes. It assumes the caller has already authorized initialization, checked compatibility and qualified the mapping. It does not issue real flash commands. Expected output is 7,310 simulated operation boundaries and the header vector above.

~~~python
import struct, zlib

N, SIZE = 2901, 8192
BLANK = b'\xff' * SIZE
def be(n):
    return struct.pack('>I', n)
def crc(data):
    return zlib.crc32(data) & 0xffffffff

def record(seq, payload):
    assert len(payload) == N and 1 <= seq <= 0xffffffff
    prefix = b'ETNG' + struct.pack('>HHI', 1, N, seq)
    return prefix + be(crc(prefix + payload)) + payload + b'\xff' + b'\x00\x00'

def parse(s):
    if len(s) != SIZE or s[0xb66:0xb68] != b'\0\0':
        return None
    magic, version, length, seq, check = struct.unpack_from('>4sHHII', s)
    if (magic, version, length) != (b'ETNG', 1, N) or not seq:
        return None
    data = bytes(s[16:16+N])
    if s[0xb65] != 255 or crc(s[:12] + data) != check:
        return None
    return seq, data

def latest(banks):
    rows = [(r[0], i, r[1]) for i, s in enumerate(banks)
            if (r := parse(s)) is not None]
    if len(rows) == 2 and rows[0][0] == rows[1][0]:
        raise ValueError('ambiguous generation')
    return max(rows, default=(0, None, None))

def plan(banks, data):
    seq, active, old = latest(banks)
    if data == old:
        return
    if seq == 0xffffffff:
        raise ValueError('generation exhausted')
    target = 0 if active is None else 1-active
    rec = record(seq+1, data)
    # Always re-erase the destination, even if it looks blank after a reset.
    yield target, 'erase', 0, None
    for pos in range(0, 0xb66, 2):
        word = rec[pos:pos+2]
        if word != b'\xff\xff':
            yield target, 'program', pos, word
    yield target, 'verify', 0, rec[:0xb66]
    yield target, 'commit', 0xb66, rec[0xb66:]

def apply(banks, op):
    idx, action, pos, value = op
    s = banks[idx]
    if action == 'erase':
        s[:] = BLANK
    elif action == 'verify':
        assert s[:pos+len(value)] == value and s[0xb66:0xb68] == b'\xff\xff'
    else:
        assert s[pos:pos+2] == b'\xff\xff'
        s[pos:pos+2] = value

if __name__ == '__main__':
    banks = [bytearray(BLANK), bytearray(BLANK)]
    count = 0
    for gen in range(1, 6):
        prev, owner, previous = latest(banks)
        new = bytes((gen + k) & 255 for k in range(N))
        for op in plan(banks, new):
            idx, action, offset, value = op
            assert idx != owner
            if action == 'erase':
                for cut in (1, 12, 2918, SIZE//2):
                    torn = [s.copy() for s in banks]
                    torn[idx][:cut] = BLANK[:cut]
                    assert latest(torn) == (prev, owner, previous)
            if action == 'commit':
                banks[idx][offset:offset+2] = b'\x00\xff'
                assert latest(banks) == (prev, owner, previous)
                banks[idx][offset:offset+2] = b'\xff\xff'  # restore test fixture only
            apply(banks, op)
            count += 1
            if action == 'commit':
                assert latest(banks) == (gen, idx, new)
            else:
                assert latest(banks) == (prev, owner, previous)
        assert list(plan(banks, new)) == []
    banks[latest(banks)[1]][16] ^= 1
    assert latest(banks)[0] == 4
    print(count, 'operation boundaries passed')
    print(record(1, bytes(N))[:16].hex())
~~~

## References and provenance

- [Infineon / Cypress S29AL016D datasheet, 002-01232 Rev. *A](https://www.infineon.com/assets/row/public/documents/10/57/infineon-s29al016d-16-mbit-2-m-x-8-bit-1-m-x-16-bit-3-v-boot-sector-flash-datasheet-additionaltechnicalinformation-en.pdf). See §3 for the TSOP drawing, §7 for sector organization, §8 for CFI, §§9 and 10 for command sequences and §11 for polling, particularly Figure 11.2. Verify against the fitted part before adapting to any other revision.
- [Genesis manual scan](https://www.retrogames.cz/manualy/Genesis/Star_Trek_TNG_Echoes_-_Genesis_-_Manual.pdf), printed page 8, Computer and Mission Log. The menu behavior identifies the hook targets, not their addresses.
- Board-specific inputs come from the U2 photograph, XGPro profile, the project's 2,901-byte save measurement, the reported RedKid address-zero latch and the prior stock mygalag trace in RedKid-Probe.zip. No assumption that the custom image shares the stock mapper state is required.
